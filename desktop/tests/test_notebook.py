import base64
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from seneca_desktop.backup_core import decode, encode, read_backup
from seneca_desktop.brain_core import backlinks, drafts, graph_edges, new_note, update_note
from seneca_desktop.notebook_core import NoteIndex, add_vault, inline_tags, markdown_archive, read_vault
from seneca_desktop.notebook_sync import common_revision, merge_notes
from seneca_desktop.pilot_core import EMPTY_REVISION, publish_sync, sync_heads
from seneca_desktop.workspace_core import Workspace

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWioAAAAASUVORK5CYII=')
PASSWORD = 'Disposable two-device fixture'


class NotebookTests(unittest.TestCase):
    def test_fts_tags_and_backlinks_index_more_than_one_thousand_markdown_notes(self):
        data = Workspace().data
        data['brain_notes'] = [new_note({}, f'Note {i:04}', f'Frequency {i} #wave', folder=f'Course/{i%8}')
                               for i in range(1202)]
        marker = new_note(data, 'Fourier Series', 'Decompose periodic signals. #mathematics/series', folder='Course/Signals')
        other = new_note(data, 'Fourier Series', 'A separate course glossary.', folder='Archive')
        first = data['brain_notes'][0]
        update_note(data, first, first['title'], 'See [[Course/Signals/Fourier Series#Derivation|the series]].', [])
        index = NoteIndex()
        index.refresh(data)
        self.assertEqual(len(index.search()), 1204)
        self.assertEqual([n['id'] for n in index.search('periodic #mathematics/series')], [marker['id']])
        self.assertEqual(len(index.search('frequency #wave', folder='Course/5')), 150)
        self.assertEqual(backlinks(data, marker['id']), [first])
        self.assertEqual(backlinks(data, other['id']), [])
        self.assertIn(first['id'], {e['from_id'] for e in graph_edges(data) if e['to_id'] == marker['id']})
        self.assertEqual(len(decode(encode({'workspace':data}))['workspace']['brain_notes']), 1204)
        update_note(data, marker, marker['title'], 'Replace an obsolete definition. #new', [])
        index.refresh(data)
        self.assertFalse(index.search('periodic #mathematics/series'))
        self.assertEqual(index.search('obsolete #new')[0]['id'], marker['id'])

    def test_vault_import_and_zip_roundtrip_with_folder_link_tags_and_image(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            vault = root/'My Vault'
            (vault/'Signals').mkdir(parents=True)
            (vault/'Images').mkdir()
            (vault/'.obsidian').mkdir()
            (vault/'.obsidian'/'internal.md').write_text('Ignore preferences.', encoding='utf-8')
            (vault/'Signals'/'Fourier Series.md').write_text(
                '---\ntags:\n  - school\n  - math/series\n---\n\n# Main\nSee [[Overview]].\n![[Images/map.png]]',
                encoding='utf-8', newline='\r\n')
            (vault/'Overview.md').write_text('Review [[Signals/Fourier Series]].', encoding='utf-8')
            (vault/'Images'/'map.png').write_bytes(PNG)
            entries, indexed_images = read_vault(vault)
            notes, assets = add_vault({'brain_notes':[]}, entries, indexed_images)
            found = next(n for n in notes if n.get('folder') == 'Signals')
            data = {'brain_notes':notes, 'brain_assets':assets}
            self.assertEqual(inline_tags(found['body']), {'school', 'math/series'})
            self.assertEqual(len(backlinks(data, found['id'])), 1)
            self.assertIn('seneca-image:', found['body'])
            archive = root/'extracted'
            with ZipFile(BytesIO(markdown_archive(data))) as exported:
                self.assertIn('Signals/Fourier Series.md', exported.namelist())
                self.assertTrue(any(p.startswith('_attachments/') for p in exported.namelist()))
                exported.extractall(archive)
            notes_again, assets_again = add_vault({'brain_notes':[]}, *read_vault(archive))
            self.assertEqual(found['body'], next(n['body'] for n in notes_again if n.get('folder') == 'Signals'))
            self.assertEqual(assets_again, assets)

    def test_two_profiles_preserve_both_conflicting_edits_and_merge_independent_notes(self):
        model = Workspace()
        course = model.add_subject('Signals')
        note = new_note(model.data, 'Fourier Series', 'Shared definition.', course['id'], folder='Lecture')
        extra = new_note(model.data, 'Transforms', 'Shared extra.', course['id'])
        with TemporaryDirectory() as directory:
            first = publish_sync(directory, {'workspace':model.data}, PASSWORD, EMPTY_REVISION)
            starting = read_backup(str(sync_heads(directory)[0][1]), PASSWORD)
            device_a, device_b = deepcopy(starting), deepcopy(starting)
            device_b['tutor'] = {'api_key':'DEVICE-LOCAL-ONLY'}
            update_note(device_a['workspace'], device_a['workspace']['brain_notes'][0], note['title'], 'Edit on A.', [])
            update_note(device_b['workspace'], device_b['workspace']['brain_notes'][0], note['title'], 'Edit on B.', [])
            update_note(device_b['workspace'], device_b['workspace']['brain_notes'][1], extra['title'], 'Only edited on B.', [])
            drafts(device_a['workspace'])[note['id']] = {'title':'', 'body':'An unfinished A draft.', 'tags':'', 'folder':'Lectures'}
            a_revision = publish_sync(directory, device_a, PASSWORD, first)
            _, path = sync_heads(directory)[0]
            incoming = read_backup(str(path), PASSWORD)
            base = common_revision(directory, first, a_revision, PASSWORD)
            combined, conflicts = merge_notes(device_b, incoming, base)
            self.assertEqual(conflicts, ['Fourier Series (conflict)'])
            by_title = {n['title']:n for n in combined['workspace']['brain_notes']}
            self.assertEqual(by_title['Fourier Series']['id'], note['id'])
            self.assertEqual(by_title['Fourier Series']['body'], 'Edit on B.')
            self.assertEqual(by_title[conflicts[0]]['body'], 'Edit on A.')
            self.assertEqual(by_title['Transforms']['body'], 'Only edited on B.')
            fork_id = by_title[conflicts[0]]['id']
            self.assertEqual(drafts(combined['workspace'])[fork_id]['body'], 'An unfinished A draft.')
            self.assertEqual(combined['tutor']['api_key'], 'DEVICE-LOCAL-ONLY')
            tip = publish_sync(directory, combined, PASSWORD, a_revision)
            _, path = sync_heads(directory)[0]
            pulled, no_extra_conflicts = merge_notes(device_a, read_backup(str(path), PASSWORD),
                                                     common_revision(directory, a_revision, tip, PASSWORD))
            self.assertNotIn(b'DEVICE-LOCAL-ONLY', path.read_bytes())
            self.assertFalse(no_extra_conflicts)
            self.assertEqual({n['id']:n for n in pulled['workspace']['brain_notes']},
                             {n['id']:n for n in combined['workspace']['brain_notes']})

    def test_deleted_note_racing_edit_is_recovered_with_shared_version(self):
        workspace = Workspace().data
        note = new_note(workspace, 'Observation', 'Baseline words')
        baseline = {'workspace':workspace}
        remote = deepcopy(baseline)
        update_note(remote['workspace'], remote['workspace']['brain_notes'][0], note['title'], 'Updated words', [])
        local = deepcopy(baseline)
        local['workspace']['brain_notes'].clear()
        merged, conflicts = merge_notes(local, remote, baseline)
        self.assertEqual(conflicts, ['Observation (conflict)'])
        self.assertEqual({n['body'] for n in merged['workspace']['brain_notes']}, {'Baseline words','Updated words'})
