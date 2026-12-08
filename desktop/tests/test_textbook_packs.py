import json, sqlite3, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace

from seneca_desktop import hardware_tier
from seneca_desktop.backup_core import excerpt as backup_excerpt
from seneca_desktop.document_core import Excerpt, citation_check, context
from seneca_desktop import pack_core
from seneca_desktop.pack_core import (Pack, PackLibrary, PackSet, build_pack, chunk_markdown, fts_query, merge,
                                       parse_catalog, status)
from seneca_desktop.source_evidence import CITATION
from tests.test_documents import pdf_fixture
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

CHEM = '''# Kinetics

A first-order reaction has a rate proportional to the concentration of one reactant. Its half-life is constant
and equals ln 2 divided by the rate constant k.

# Coordination compounds

Transition metals form coordination complexes in which ligands donate electron pairs to a central metal ion.
The coordination number counts the donor atoms bonded to the metal.
'''
NUCLEAR = '''## Nuclear decay

Alpha decay emits a helium-4 nucleus. Beta decay converts a neutron into a proton and emits an electron.
Every radioactive isotope decays with first-order kinetics.
'''


def source(file, licence='cc-by-4.0', **extra):
    return {'file': file, 'title': file.split('.')[0].title(), 'license': licence,
            'attribution': 'Example Authors, CC BY 4.0', **extra}


class PackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)  # cleanups run last-in-first-out: packs close before the folder goes
        self.root = Path(self.temp.name)
        self.addCleanup(self.no_open_files)
        self.folder = self.root / 'src'
        self.folder.mkdir()
        (self.folder / 'chem.md').write_text(CHEM, 'utf-8')
        (self.folder / 'nuclear.md').write_text(NUCLEAR, 'utf-8')

    def no_open_files(self):
        """Windows cannot delete open files; catch leaked handles on any platform that can list them."""
        fds = Path('/proc/self/fd')
        if fds.is_dir():
            root = str(self.root.resolve())
            leaked = [str(p.resolve()) for p in fds.iterdir() if str(p.resolve(strict=False)).startswith(root)]
            self.assertEqual(leaked, [], 'pack files left open')

    def library(self):
        library = PackLibrary(self.root)
        self.addCleanup(library.close)
        return library

    def pack(self, sources=None, name='chem.senecapack', ident='chem-2'):
        sources = sources or [source('chem.md'), source('nuclear.md', 'cc0-1.0')]
        (self.folder / 'pack.json').write_text(json.dumps({'id': ident, 'title': 'Chemistry 2', 'subject': 'Chemistry',
                                                           'sources': sources}), 'utf-8')
        return build_pack(self.folder, self.root / name)

    def test_markdown_chunks_follow_headings_and_size(self):
        parts = list(chunk_markdown(CHEM))
        self.assertEqual([p[0] for p in parts], ['Kinetics', 'Coordination compounds'])
        long = list(chunk_markdown('# A\n\n' + 'word sentence. ' * 400, size=500))
        self.assertTrue(all(len(text) <= 500 for _, text in long) and len(long) > 5)

    def test_build_search_and_citations(self):
        info, count, digest = self.pack()
        self.assertEqual((info['id'], count, len(digest)), ('chem-2', 3, 64))
        library = self.library()
        self.assertEqual(library.packs, [])
        library.install(self.root / 'chem.senecapack')
        found = library.search('What is the half-life of a first-order reaction?', 3, 1000)
        self.assertIn('ln 2', found[0].text)
        self.assertEqual(found[0].citation, 'T1 p.1')
        self.assertEqual(found[0].name, 'Chem (CC BY 4.0)')
        self.assertTrue(all(CITATION.fullmatch('[' + e.citation + ']') for e in found))
        self.assertEqual(len({e.citation.split()[0] for e in found}), len({e.document for e in found}))
        answer = 'Half-life is ln2/k [T1 p.1]. Also [T9 p.9].'
        self.assertEqual(citation_check(answer, found), (['T1 p.1'], ['T9 p.9']))
        self.assertEqual(backup_excerpt(found[0].__dict__)['citation'], 'T1 p.1')
        self.assertEqual(library.search('the and what', 3, 1000), [])

    def test_pdf_sources_cite_real_pages(self):
        (self.folder / 'book.pdf').write_bytes(pdf_fixture(['Intro text', 'Electronegativity increases across a period.']))
        self.pack([source('book.pdf')])
        library = self.library()
        library.install(self.root / 'chem.senecapack')
        hit = library.search('electronegativity period', 1, 500)[0]
        self.assertEqual((hit.citation, hit.page), ('T1 p.2', 2))
        self.assertIn('page 2', hit.label)

    def test_manifest_rules(self):
        cases = [[source('chem.md', 'all-rights-reserved')], [{**source('chem.md'), 'attribution': ''}],
                 [source('../outside.md')], [source('chem.md', url='http://example.com')], [source('chem.docx')]]
        for sources in cases:
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                self.pack(sources)
        with self.assertRaises(ValueError):
            self.pack(ident='Bad ID')
        self.pack()
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.pack()
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ['chem.senecapack', 'src'])

    def test_untrusted_files_are_rejected_and_reported(self):
        junk = self.root / 'junk.senecapack'
        junk.write_bytes(b'not sqlite at all' * 100)
        other = self.root / 'other.senecapack'
        db = sqlite3.connect(other)
        db.execute('CREATE TABLE notes(x)')
        db.close()
        for path in (junk, other):
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                Pack(path)
        self.pack()
        library = self.library()
        library.install(self.root / 'chem.senecapack')
        (library.folder / 'junk.senecapack').write_bytes(junk.read_bytes())
        library.reload()
        self.assertEqual((len(library.packs), library.problems), (1, ['junk.senecapack']))
        with self.assertRaisesRegex(ValueError, 'already installed'):
            library.install(self.root / 'chem.senecapack')
        library.install(self.root / 'chem.senecapack', replace=True)
        with self.assertRaises(ValueError):
            library.install(junk)

    def test_query_keeps_phrases_short_terms_and_student_shorthand(self):
        self.assertEqual(fts_query('When should I use integration by parts?'),
                         '"integration by parts" OR "integration" OR "parts"')
        self.assertIn('"trigonometric substitution"', fts_query('trig substitution'))
        self.assertIn('"ka"', fts_query('How do I find Ka from pH?'))
        self.assertEqual(fts_query('what is the'), '')
        self.assertNotIn('""', fts_query('"quoted" sn2 "'))

    def test_merge_keeps_student_sources_within_budget(self):
        mine = [Excerpt(f'S{i} p.1', 'a' * 32, 'Notes', 1, 'PDF page 1', 'x' * 1800) for i in range(1, 7)]
        book = [Excerpt(f'T{i} p.1', 'b' * 32, 'Book', 1, 'Textbook', 'y' * 1200) for i in range(1, 4)]
        merged = merge(mine, book)
        self.assertEqual(merged[:6], mine)
        self.assertLessEqual(len(context(merged)), 13500)
        self.assertEqual(len(merge([], book)), 3)

    def test_study_window_adds_textbooks_and_respects_opt_out(self):
        from seneca_desktop.study_window import StudyWindow
        self.pack()
        library = self.library()
        library.install(self.root / 'chem.senecapack')
        window = SimpleNamespace(profile=None, packs=library, tier=hardware_tier.BY_NAME['medium'])
        added = StudyWindow.with_textbooks(window, [], 'ligands coordination number')
        self.assertTrue(added and added[0].citation.startswith('T'))
        window.profile = SimpleNamespace(data={'textbook_packs': False})
        self.assertEqual(StudyWindow.with_textbooks(window, [], 'ligands'), [])


    def two_packs(self):
        chem = self.root / 'c'
        hist = self.root / 'h'
        for folder in (chem, hist):
            folder.mkdir()
        (chem / 'acids.md').write_text('# Weak acids\n\nThe acid ionization constant Ka relates to pH through the equilibrium concentrations.\n\n'
                                       + '\n\n'.join(f'# Topic {i}\n\nKa and pH and buffers appear in acid problem {i}.' for i in range(30)), 'utf-8')
        (hist / 'egypt.md').write_text('# Egypt\n\nThe ka was the life force of a person in Egyptian belief.\n\n'
                                       + '\n\n'.join(f'# Dynasty {i}\n\nPharaohs built temples and tombs in dynasty {i}.' for i in range(30)), 'utf-8')
        packs = []
        for folder, ident in ((chem, 'chem'), (hist, 'hist')):
            (folder / 'pack.json').write_text(json.dumps({'id': ident, 'title': ident, 'subject': ident,
                                                          'sources': [{'file': next(folder.glob('*.md')).name, 'title': ident,
                                                                       'license': 'cc0-1.0'}]}), 'utf-8')
            build_pack(folder, self.root / f'{ident}.senecapack')
            packs.append(Pack(self.root / f'{ident}.senecapack'))
            self.addCleanup(packs[-1].close)
        return packs

    def test_library_wide_ranking_beats_a_word_rare_in_one_book(self):
        packs = self.two_packs()
        top = PackSet(packs).search('How do I find Ka from pH?', 3)
        self.assertEqual(top[0].pack, 'chem')
        self.assertTrue(all(hit.pack == 'chem' for hit in top))

    def test_catalog_validation_status_and_removal(self):
        self.pack()
        digest = pack_core.sha256(self.root / 'chem.senecapack')
        row = {'id': 'chem-2', 'title': 'Chemistry 2', 'subject': 'Chemistry', 'books': ['Chemistry 2e'],
               'license': 'CC BY-NC-SA 4.0', 'size': (self.root / 'chem.senecapack').stat().st_size, 'sha256': digest,
               'url': f'{pack_core.RELEASE_BASE}/chem-2.senecapack'}
        raw = lambda rows: json.dumps({'format': pack_core.CATALOG_FORMAT, 'version': 1, 'packs': rows}).encode()
        [entry] = parse_catalog(raw([row]))
        self.assertEqual((entry.id, entry.books), ('chem-2', ('Chemistry 2e',)))
        bad = [{**row, 'url': 'https://example.com/chem-2.senecapack'}, {**row, 'sha256': 'x' * 64}, {**row, 'license': 'GPL'},
               {**row, 'size': 0}, {**row, 'id': '../x'}, {**row, 'books': []}]
        for case in bad:
            with self.subTest(case=case), self.assertRaises(ValueError):
                parse_catalog(raw([case]))
        with self.assertRaises(ValueError):
            parse_catalog(raw([row, row]))
        with self.assertRaises(ValueError):
            parse_catalog(b'{"format":"other","version":1,"packs":[]}')
        library = self.library()
        self.assertEqual(status(entry, library.installed()), 'Available')
        library.install(self.root / 'chem.senecapack')
        self.assertEqual(status(entry, library.installed()), 'Installed')
        self.assertEqual(status(pack_core.CatalogEntry(*[*entry.__dict__.values()][:6], 'f' * 64, entry.url),
                                library.installed()), 'Update available')
        library.remove('chem-2')
        self.assertEqual((library.packs, list(library.folder.iterdir())), ([], []))
        with self.assertRaises(ValueError):
            library.remove('../../etc')

    def test_settings_page_lists_installs_and_removes(self):
        from seneca_desktop.packs_page import PacksPage
        self.pack()
        digest = pack_core.sha256(self.root / 'chem.senecapack')
        entry = pack_core.CatalogEntry('chem-2', 'Chemistry 2', 'Chemistry', ('Chemistry 2e',), 'CC BY-NC-SA 4.0',
                                       (self.root / 'chem.senecapack').stat().st_size, digest, f'{pack_core.RELEASE_BASE}/chem-2.senecapack')
        study = SimpleNamespace(packs=self.library())
        page = PacksPage(SimpleNamespace(profile=None, study=study), root=self.root / 'data')
        self.addCleanup(page.shutdown)
        page.show_catalog([entry])
        self.assertEqual(page.table.item(0, 4).text(), 'Available')
        page.table.selectRow(0)
        self.assertTrue(page.install_button.isEnabled())
        self.assertFalse(page.remove_button.isEnabled())
        download = self.root / 'download.senecapack'
        download.write_bytes((self.root / 'chem.senecapack').read_bytes())
        page.install(entry, str(download))
        self.assertIsNone(study.packs)
        self.assertEqual(page.table.item(0, 4).text(), 'Installed')
        self.assertIn('Installed Chemistry 2', page.state.text())
        page.table.selectRow(0)
        page.remove_selected()
        self.assertEqual(page.table.item(0, 4).text(), 'Available')
        self.assertEqual(list((self.root / 'data' / 'packs').iterdir()), [])
        page.failed('Could not reach the Seneca pack release.')
        self.assertTrue(page.refresh.isEnabled())
        app.processEvents()


class TierTests(unittest.TestCase):
    def test_recommendations(self):
        gib = hardware_tier.GIB
        pick = lambda memory, cpus=8: hardware_tier.recommend(memory, cpus).name
        self.assertEqual([pick(4 * gib), pick(8 * gib), pick(16 * gib), pick(32 * gib), pick(None)],
                         ['cloud', 'small', 'medium', 'large', 'small'])
        self.assertEqual(pick(16 * gib, 2), 'small')
        self.assertEqual(pick(4 * gib, 2), 'cloud')
        self.assertIn('16 GB', hardware_tier.summary(hardware_tier.detect(), 16 * gib))

    def test_detect_reads_this_machine(self):
        memory = hardware_tier.total_memory()
        self.assertTrue(memory is None or memory > 0)
        self.assertIn(hardware_tier.detect(), hardware_tier.TIERS)


if __name__ == '__main__':
    unittest.main()
