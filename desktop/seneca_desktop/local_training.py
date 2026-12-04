"""Prepare reviewed, provider-independent chat examples for an offline tutor."""
import json

from .backup_crypto import decrypt, encrypt
from .privacy import scrub

MIN_EXAMPLES = 8
MAX_EXAMPLES = 128
MAX_CANDIDATES = 500
MAX_CHARS = 4000
MAX_FILE_BYTES = 4 * 1024 * 1024
DATA_FORMAT = 'seneca-local-tutor-examples'


def clean_example(question, answer, terms=()):
    pair = []
    redactions = set()
    for text in (question, answer):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_CHARS:
            raise ValueError(f'Enter between 1 and {MAX_CHARS:,} characters in each field.')
        if any(marker in text for marker in ('<|im_start|>', '<|im_end|>', '<|endoftext|>')):
            raise ValueError('Remove reserved model markers before using this exchange.')
        cleaned, matches = scrub(text.strip(), terms)
        pair.append(cleaned)
        redactions.update(matches)
    return tuple(pair), sorted(redactions)


def eligible_examples(records, terms=()):
    """Return recent, complete standalone turns. Source excerpts are never read."""
    seen = set()
    # Coarse system clocks can give newly saved conversations the same timestamp.
    for record in sorted(reversed(records), key=lambda row: row['updated'], reverse=True):
        state = record['state']
        messages = state.get('messages')
        if not isinstance(messages, list):
            continue
        source_history = state.get('source_history')
        source_history = source_history if isinstance(source_history, dict) else {}
        end = len(messages) - len(messages) % 2
        for answer_index in range(end - 1, 0, -2):
            if source_history.get(str(answer_index)):
                continue
            user, assistant = messages[answer_index - 1:answer_index + 1]
            if not isinstance(user, dict) or not isinstance(assistant, dict):
                continue
            if user.get('role') != 'user' or assistant.get('role') != 'assistant':
                continue
            try:
                pair, _ = clean_example(user.get('content'), assistant.get('content'), terms)
            except ValueError:
                continue
            if pair in seen:
                continue
            seen.add(pair)
            yield pair
            if len(seen) == MAX_CANDIDATES:
                return


def validated_examples(pairs):
    if not isinstance(pairs, (list, tuple)) or not MIN_EXAMPLES <= len(pairs) <= MAX_EXAMPLES:
        raise ValueError(f'Choose {MIN_EXAMPLES}–{MAX_EXAMPLES} unique exchanges.')
    result = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError('A training exchange must contain a question and an answer.')
        cleaned, redactions = clean_example(*pair)
        if redactions:
            raise ValueError('Remove detected private information before training.')
        result.append(cleaned)
    if len(set(result)) != len(result):
        raise ValueError('Remove duplicate training exchanges.')
    return result


def pack_examples(pairs, password):
    payload = {'format': DATA_FORMAT, 'version': 1, 'exchanges': validated_examples(pairs)}
    raw = encrypt(json.dumps(payload, ensure_ascii=False).encode('utf-8'), password)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError('The training file is too large. Select fewer examples.')
    return raw


def unpack_examples(raw, password):
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError('The training file is too large.')
    payload = json.loads(decrypt(raw, password))
    if (not isinstance(payload, dict) or payload.get('format') != DATA_FORMAT
            or type(payload.get('version')) is not int or payload['version'] != 1):
        raise ValueError('Choose an encrypted Seneca training file.')
    return validated_examples(payload.get('exchanges'))
