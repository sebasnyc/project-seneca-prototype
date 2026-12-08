"""Build one pack per OpenStax book (volumes grouped) plus catalog.json for the pack release.

  python tools/openstax_catalog.py REPOS_DIR OUTPUT_DIR

REPOS_DIR holds sparse clones of github.com/openstax/osbooks-* (collections + modules).
"""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openstax_pack import convert  # noqa: E402
from seneca_desktop.pack_core import CATALOG_FORMAT, RELEASE_BASE, SUFFIX, Pack, build_pack  # noqa: E402

SUBJECTS = [
    ('Statistics & Data Science', ('statistics', 'data-science')),
    ('Mathematics', ('algebra', 'calculus', 'precalculus', 'prealgebra', 'contemporary-mathematics')),
    ('Physics', ('physics',)),
    ('Chemistry', ('chemistry',)),
    ('Biology & Health', ('biology', 'anatomy', 'microbiology', 'healthcare', 'neuroscience')),
    ('Astronomy', ('astronomy',)),
    ('Computer Science & IT', ('python', 'information-systems', 'software-skills')),
    ('Engineering', ('manufacturing',)),
    ('Economics', ('economics',)),
    ('Business', ('business', 'entrepreneurship', 'finance', 'accounting', 'marketing', 'intellectual-property')),
    ('Social Sciences', ('government', 'anthropology', 'political-science', 'sociology', 'psychology', 'lifespan')),
    ('Humanities', ('philosophy', 'history', 'writing')),
    ('College Success', ('college-success',)),
]


def subject(slug):
    return next(name for name, keys in SUBJECTS if any(k in slug for k in keys))


def series(title):
    return re.sub(r',?\s+Volume\s+\d+\b.*$', '', title)


def collections(root):
    seen = {}
    for path in sorted(Path(root).glob('*/collections/*.collection.xml')):
        seen.setdefault(path.name, path)  # the same book can appear in a bundle and a single repo
    groups = {}
    for name, path in seen.items():
        slug = name.removesuffix('.collection.xml')
        groups.setdefault(re.sub(r'-volume-\d+$', '', slug), []).append(path)
    return {key: sorted(paths, key=lambda p: p.name) for key, paths in sorted(groups.items())}


NOTES = '''Offline textbook packs for Seneca's tutor. Install them from **Settings → Textbooks**: Seneca downloads `catalog.json`, then checks each pack's size and SHA-256 before installing.

Each pack is a read-only SQLite FTS5 index of one OpenStax book (multi-volume series grouped), converted from OpenStax's own source at github.com/openstax/osbooks-*. Figures are kept as captions and math as linear text; end-of-chapter exercises are omitted.

This is a pre-release, so the app updater and download page keep using the latest Seneca app release.

## Attribution

All books © OpenStax, Rice University, used under their stated licenses. Every book is free at https://openstax.org. Seneca shows each book's license beside every cited passage. CC BY-NC-SA material may not be used commercially.

| Pack | Books | License |
|---|---|---|
'''


def notes(catalog):
    return NOTES + ''.join(f"| `{p['id']}` | {', '.join(p['books'])} | {p['license']} |\n" for p in catalog)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('repos', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--notes', type=Path, help='also write release notes with the attribution table')
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=False)
    catalog, failures = [], []
    for key, paths in collections(args.repos).items():
        ident = 'openstax-' + key
        try:
            books = [convert(path) for path in paths]
            with tempfile.TemporaryDirectory() as folder:
                sources = []
                for info, text in books:
                    file = info['slug'] + '.md'
                    (Path(folder) / file).write_text(text, 'utf-8')
                    url = f'https://openstax.org/details/books/{info["slug"]}'
                    sources.append({'file': file, 'title': info['title'], 'author': 'OpenStax', 'license': info['license'],
                                    'url': url, 'attribution': f'{info["title"]} by OpenStax is licensed under '
                                                               f'{info["license"]}. Access for free at {url}'})
                title = series(books[0][0]['title']) if len(books) > 1 else books[0][0]['title']
                (Path(folder) / 'pack.json').write_text(json.dumps({'id': ident, 'title': title, 'subject': subject(key),
                                                                    'sources': sources}), 'utf-8')
                _, count, digest = build_pack(folder, args.output / (ident + SUFFIX))
            pack = Pack(args.output / (ident + SUFFIX))
            pack.check()
            pack.close()
            licences = sorted({info['license'] for info, _ in books})
            catalog.append({'id': ident, 'title': title, 'subject': subject(key),
                            'books': [info['title'] for info, _ in books], 'license': licences[0] if len(licences) == 1 else
                            'CC BY-NC-SA 4.0' if 'CC BY-NC-SA 4.0' in licences else licences[0],
                            'size': (args.output / (ident + SUFFIX)).stat().st_size, 'sha256': digest,
                            'url': f'{RELEASE_BASE}/{ident}{SUFFIX}', 'passages': count})
            print(f'{ident}: {len(books)} book(s), {count} passages')
        except Exception as error:  # one bad book must not stop the catalog
            failures.append(f'{ident}: {error}')
            print('FAILED', failures[-1], file=sys.stderr)
    (args.output / 'catalog.json').write_text(json.dumps({'format': CATALOG_FORMAT, 'version': 1, 'packs': catalog},
                                                         indent=1, ensure_ascii=False) + '\n', 'utf-8')
    if args.notes:
        args.notes.write_text(notes(catalog), 'utf-8')
    print(f'{len(catalog)} packs, {len(failures)} failed')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
