import unittest

from seneca_desktop.chat_history import ChatLibrary
from seneca_desktop.local_training import eligible_examples, pack_examples, unpack_examples


class LocalTrainingTests(unittest.TestCase):
    def test_examples_from_existing_history_filter_sources_drafts_and_private_data(self):
        def pair(question, answer):
            return [{'role': 'user', 'content': question}, {'role': 'assistant', 'content': answer}]

        library = ChatLibrary({'study': {
            'provider': {'api_key': 'unused-api-key'},
            'messages': pair('Standalone question', 'Email help@example.org') +
                        pair('Has an attached note', 'Copied passage'),
            'source_history': {'3': [{'text': 'Secret attached passage'}]},
            'draft': 'Private unsent question',
        }})
        library.create('New conversation', {'messages':
                       pair('Newer question', 'Private school word') + pair('Missing question', None)})
        for record in library.records:
            record['updated'] = '2026-12-04T15:00:00+00:00'
        self.assertEqual(list(eligible_examples(library.records, ['Private school'])), [
            ('Newer question', '[PRIVATE] word'), ('Standalone question', 'Email [PRIVATE EMAIL]'),
        ])

    def test_only_approved_unique_pairs_roundtrip_using_a_password(self):
        password = 'disposable test password'
        pairs = [(f'Question {i}', f'Reviewed reply {i}') for i in range(8)]
        raw = pack_examples(pairs, password)
        self.assertNotIn(b'Reviewed reply', raw)
        self.assertEqual(unpack_examples(raw, password), pairs)
        with self.assertRaises(ValueError):
            unpack_examples(raw, 'incorrect password')
        with self.assertRaises(ValueError):
            pack_examples(pairs[:7], password)
        with self.assertRaises(ValueError):
            pack_examples(pairs[:7] + [pairs[0]], password)
        with self.assertRaises(ValueError):
            pack_examples(pairs[:7] + [('private?', 'api key: example-key')], password)
