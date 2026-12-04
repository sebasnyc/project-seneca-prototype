"""Local practice order and transparent knowledge tracing."""

from collections import deque
from datetime import datetime

BLOOM_LEVELS = ('Remember', 'Understand', 'Apply', 'Analyze', 'Evaluate', 'Create')
BLOOM_PROMPT = 'Include a bloom field with one of: ' + ', '.join(BLOOM_LEVELS) + '. '

INITIAL, LEARN, GUESS, SLIP = .20, .12, .25, .10


def interleaved_items(decks, selected, limit):
    if not selected.get('subject'):
        return []
    topics = {}
    course_decks = [selected] + [deck for deck in decks if deck['id'] != selected['id']
                                and deck.get('subject') == selected['subject']
                                and deck['kind'] == selected['kind'] and deck.get('topic')]
    for deck in course_decks:
        topics.setdefault(deck.get('topic'), deque()).extend(
            (deck, index) for index in range(len(deck['items'])))
    if len(topics) < 2:
        return []
    active = deque(topics.values())
    items = []
    while active and len(items) < limit:
        topic = active.popleft()
        items.append(topic.popleft())
        if topic:
            active.append(topic)
    return items


def topic_mastery(data, subject, topic):
    if subject is None or topic is None:
        return None, []
    timed = []
    for row in data.get('attempts', []):
        if (row.get('subject') != subject or row.get('topic') != topic or row.get('kind') != 'quiz'
                or row.get('key_reviewed') is not True or type(row.get('match')) is not bool):
            continue
        try:
            when = datetime.fromisoformat(row['when'])
            if when.tzinfo is not None:
                timed.append((when, row))
        except (KeyError, TypeError, ValueError):
            continue
    timed.sort(key=lambda event: event[0])
    probability = INITIAL
    for _, row in timed:
        if row['match']:
            known = probability * (1 - SLIP)
            unknown = (1 - probability) * GUESS
        else:
            known = probability * SLIP
            unknown = (1 - probability) * (1 - GUESS)
        posterior = known / (known + unknown)
        probability = posterior + (1 - posterior) * LEARN
    return (probability if timed else None), [row for _, row in timed]
