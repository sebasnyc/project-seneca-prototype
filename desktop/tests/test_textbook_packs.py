import json, sqlite3, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace

from seneca_desktop import hardware_tier
from seneca_desktop.backup_core import excerpt as backup_excerpt
from seneca_desktop.document_core import Excerpt, citation_check, context
from seneca_desktop.pack_core import Pack, PackLibrary, build_pack, chunk_markdown, fts_query, merge
from seneca_desktop.source_evidence import CITATION
from tests.test_documents import pdf_fixture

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
        self.root = Path(self.temp.name)
        self.folder = self.root / 'src'
        self.folder.mkdir()
        (self.folder / 'chem.md').write_text(CHEM, 'utf-8')
        (self.folder / 'nuclear.md').write_text(NUCLEAR, 'utf-8')

    def tearDown(self):
        self.temp.cleanup()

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
