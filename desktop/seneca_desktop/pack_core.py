"""Offline textbook packs: prebuilt SQLite FTS5 indexes of openly licensed study material.

Packs are built once on a developer machine (tools/build_pack.py) and installed read-only.
Search is lexical BM25, so a school laptop needs no embedding model, GPU or network.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import tempfile
import uuid

from .document_core import Excerpt, context

FORMAT = 'seneca-subject-pack'
VERSION = '1'
SUFFIX = '.senecapack'
MAX_PACK = 512 * 1024 * 1024
MAX_SOURCE = 256 * 1024 * 1024
MAX_MANIFEST = 256 * 1024
MAX_PASSAGE = 4000
CHUNK = 1100
CONTEXT_BUDGET = 13500
LICENSES = {
    'cc-by-4.0': 'CC BY 4.0', 'cc-by-sa-4.0': 'CC BY-SA 4.0', 'cc-by-nc-4.0': 'CC BY-NC 4.0',
    'cc-by-nc-sa-4.0': 'CC BY-NC-SA 4.0', 'cc0-1.0': 'CC0 1.0', 'public-domain': 'Public domain',
}
NEEDS_CREDIT = {'cc-by-4.0', 'cc-by-sa-4.0', 'cc-by-nc-4.0', 'cc-by-nc-sa-4.0'}
PACK_ID = re.compile(r'[a-z0-9][a-z0-9-]{2,63}')
STOP = frozenset('the and for are but not you your what why how does did this that with from have has was were can could '
                 'would should will about into than then them they their there here when where which who whom explain '
                 'please help tell show give find use using used mean means meaning define definition example examples question '
                 'of to in is it an as at be by do if me my no on or so up we am go he us'.split())
ALIASES = {'trig': 'trigonometric', 'ibp': 'integration by parts', 'usub': 'u substitution', 'u-sub': 'u substitution',
           'rxn': 'reaction', 'eqn': 'equation', 'deriv': 'derivative', 'derivs': 'derivatives', 'orgo': 'organic',
           'em': 'electromagnetic', 'emf': 'electromotive force', 'ode': 'differential equation', 'odes': 'differential equations'}
ALIAS = re.compile(r'(?<![\w-])(' + '|'.join(map(re.escape, sorted(ALIASES, key=len, reverse=True))) + r')(?![\w-])')
SCHEMA = '''
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE sources(id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL, license TEXT NOT NULL,
                     url TEXT NOT NULL, attribution TEXT NOT NULL);
CREATE TABLE passages(id INTEGER PRIMARY KEY, source INTEGER NOT NULL REFERENCES sources(id), kind TEXT NOT NULL,
                      ordinal INTEGER NOT NULL, section TEXT NOT NULL, text TEXT NOT NULL);
CREATE VIRTUAL TABLE search USING fts5(text, section, content='passages', content_rowid='id', tokenize='porter unicode61');
'''


def _text(value, name, limit, *, required=True):
    if value is None and not required:
        return ''
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f'Pack {name} must be text of up to {limit} characters.')
    if any(ord(c) < 32 for c in value):
        raise ValueError(f'Pack {name} contains control characters.')
    return value.strip()


def _license(value):
    key = _text(value, 'license', 40).casefold().replace(' ', '-')
    if key not in LICENSES:
        raise ValueError('Packs accept only open licenses: ' + ', '.join(LICENSES.values()) + '.')
    return key


def _source(raw, folder):
    if not isinstance(raw, dict):
        raise ValueError('Each pack source must be an object.')
    name = _text(raw.get('file'), 'file', 255)
    path = (folder / name).resolve()
    if folder not in path.parents or path.suffix.lower() not in {'.md', '.txt', '.pdf'}:
        raise ValueError(f'{name}: use a .md, .txt or .pdf file inside the pack folder.')
    licence = _license(raw.get('license'))
    url = _text(raw.get('url'), 'url', 500, required=False)
    if url and not url.startswith('https://'):
        raise ValueError(f'{name}: source URLs must use https://.')
    credit = _text(raw.get('attribution'), 'attribution', 1000, required=licence in NEEDS_CREDIT)
    return {'path': path, 'title': _text(raw.get('title'), 'title', 160),
            'author': _text(raw.get('author'), 'author', 200, required=False),
            'license': licence, 'url': url, 'attribution': credit}


def manifest(folder):
    folder = Path(folder).resolve()
    data = (folder / 'pack.json').read_bytes()
    if len(data) > MAX_MANIFEST:
        raise ValueError('pack.json is too large.')
    raw = json.loads(data.decode('utf-8'))
    if not isinstance(raw, dict):
        raise ValueError('pack.json must be an object.')
    ident = _text(raw.get('id'), 'id', 64)
    if not PACK_ID.fullmatch(ident):
        raise ValueError('Pack id must be 3–64 lowercase letters, digits or hyphens.')
    sources = raw.get('sources')
    if not isinstance(sources, list) or not 1 <= len(sources) <= 500:
        raise ValueError('List 1–500 sources in pack.json.')
    return {'id': ident, 'title': _text(raw.get('title'), 'title', 120),
            'subject': _text(raw.get('subject'), 'subject', 60), 'sources': [_source(s, folder) for s in sources]}


def _split(block, size):
    while len(block) > size:
        cut = block.rfind('. ', size // 2, size)
        cut = cut + 1 if cut > 0 else block.rfind(' ', size // 2, size)
        cut = cut if cut > 0 else size
        yield block[:cut].strip()
        block = block[cut:].strip()
    if block:
        yield block


def chunk_markdown(text, size=CHUNK):
    """Yield (section, passage) pairs, grouping paragraphs under their nearest heading."""
    section, buffer = 'Introduction', []

    def flush():
        joined = '\n\n'.join(buffer)
        buffer.clear()
        return [(section, part) for part in _split(joined, size)] if joined else []

    for block in re.split(r'\n[ \t]*\n', text.replace('\r\n', '\n')):
        block = block.strip()
        if not block:
            continue
        heading = re.match(r'#{1,6}[ \t]+([^\n]+)\n?', block)
        if heading:
            yield from flush()
            section = heading[1].strip('# ')[:120] or section
            block = block[heading.end():].strip()
            if not block:
                continue
        if buffer and sum(map(len, buffer)) + len(block) > size:
            yield from flush()
        buffer.append(block)
    yield from flush()


def _passages(source):
    if source['path'].stat().st_size > MAX_SOURCE:
        raise ValueError(f'{source["path"].name} is larger than 256 MiB.')
    if source['path'].suffix.lower() == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(str(source['path']), strict=False)
        if reader.is_encrypted:
            raise ValueError(f'{source["path"].name} is password-protected.')
        for number, page in enumerate(reader.pages, 1):
            body = re.sub(r'[ \t]+', ' ', page.extract_text() or '').strip()
            for part in _split(body, MAX_PASSAGE - 100) if body else ():
                yield 'page', number, f'Page {number}', part
        return
    text = source['path'].read_text('utf-8-sig')
    for ordinal, (section, part) in enumerate(chunk_markdown(text), 1):
        yield 'passage', ordinal, section, part


def build_pack(folder, output):
    """Build a pack and return (manifest, passage count, sha256). Never overwrites."""
    info = manifest(folder)
    output = Path(output)
    if output.suffix != SUFFIX:
        raise ValueError(f'Name the pack file with the {SUFFIX} extension.')
    if output.exists():
        raise ValueError('That pack file already exists. Choose a new name.')
    handle, temporary = tempfile.mkstemp(suffix='.tmp', dir=output.parent)
    os.close(handle)
    db = sqlite3.connect(temporary)
    try:
        db.executescript('PRAGMA journal_mode=OFF;' + SCHEMA)
        db.executemany('INSERT INTO meta VALUES (?,?)', [('format', FORMAT), ('version', VERSION), ('id', info['id']),
                                                       ('title', info['title']), ('subject', info['subject'])])
        count = 0
        for number, source in enumerate(info['sources'], 1):
            db.execute('INSERT INTO sources VALUES (?,?,?,?,?,?)', (number, source['title'], source['author'],
                       source['license'], source['url'], source['attribution']))
            for kind, ordinal, section, text in _passages(source):
                db.execute('INSERT INTO passages(source,kind,ordinal,section,text) VALUES (?,?,?,?,?)',
                           (number, kind, ordinal, section, text))
                count += 1
        if not count:
            raise ValueError('The sources contain no readable text.')
        db.execute("INSERT INTO search(search) VALUES ('rebuild')")
        db.commit()
        db.execute('VACUUM')
        db.close()
        if os.path.getsize(temporary) > MAX_PACK:
            raise ValueError('The pack is larger than 512 MiB. Split it into smaller subject packs.')
        if output.exists():
            raise ValueError('That pack file already exists. Choose a new name.')
        os.chmod(temporary, 0o644)
        os.replace(temporary, output)
    finally:
        db.close()
        if os.path.exists(temporary):
            os.unlink(temporary)
    return info, count, sha256(output)


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


@dataclass(frozen=True)
class Hit:
    score: float
    pack: str
    source: int
    kind: str
    ordinal: int
    section: str
    text: str


class Pack:
    """A validated, read-only pack. Untrusted files are opened defensively."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        info = self.path.stat()
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_PACK:
            raise ValueError('A pack must be a regular file of up to 512 MiB.')
        self.db = sqlite3.connect(self.path.as_uri() + '?mode=ro&immutable=1', uri=True, check_same_thread=False)
        try:
            if hasattr(self.db, 'setconfig'):
                self.db.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
            self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1 << 20)
            self.db.execute('PRAGMA trusted_schema=OFF')
            tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {'meta', 'sources', 'passages', 'search'} <= tables:
                raise ValueError('This file is not a Seneca textbook pack.')
            meta = dict(self.db.execute('SELECT key,value FROM meta LIMIT 32'))
            if meta.get('format') != FORMAT or meta.get('version') != VERSION:
                raise ValueError('This pack was made for a different Seneca version.')
            if not PACK_ID.fullmatch(str(meta.get('id', ''))):
                raise ValueError('This pack has an invalid id.')
            self.id = meta['id']
            self.title = _text(meta.get('title'), 'title', 120)
            self.subject = _text(meta.get('subject'), 'subject', 60)
            self.sources = {}
            for row in self.db.execute('SELECT id,title,author,license,url,attribution FROM sources LIMIT 501'):
                ident, title, author, licence, url, credit = row
                if type(ident) is not int or _license(licence) not in LICENSES:
                    raise ValueError('This pack lists a source with an unsupported license.')
                self.sources[ident] = {'title': _text(title, 'title', 160), 'author': _text(author, 'author', 200, required=False),
                                       'license': LICENSES[licence], 'url': _text(url, 'url', 500, required=False),
                                       'attribution': _text(credit, 'attribution', 1000, required=False)}
            if not 1 <= len(self.sources) <= 500:
                raise ValueError('This pack lists no sources.')
        except (sqlite3.Error, TypeError) as error:
            self.db.close()
            raise ValueError('This pack file is damaged.') from error
        except ValueError:
            self.db.close()
            raise

    def check(self):
        try:
            ok = self.db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
            ok = ok and not self.db.execute('SELECT 1 FROM passages WHERE length(text)>? OR source NOT IN (SELECT id FROM sources) LIMIT 1',
                                            (MAX_PASSAGE,)).fetchone()
        except sqlite3.Error:
            ok = False
        if not ok:
            raise ValueError('This pack file failed its integrity check.')

    def search(self, question, limit):
        query = fts_query(question)
        if not query or limit < 1:
            return []
        try:
            rows = self.db.execute(
                'SELECT bm25(search,1.0,3.0),p.source,p.kind,p.ordinal,p.section,p.text FROM search '
                'JOIN passages p ON p.id=search.rowid WHERE search MATCH ? ORDER BY bm25(search,1.0,3.0) LIMIT ?',
                (query, limit)).fetchall()
        except sqlite3.Error:
            return []
        return [Hit(score, self.id, *row) for score, *row in rows if row[0] in self.sources]

    def close(self):
        self.db.close()


def fts_query(question):
    """OR-query of content words plus quoted phrases, so exact wording ranks first."""
    text = ALIAS.sub(lambda m: ALIASES[m[1]], question.casefold())
    tokens = re.findall(r'[^\W_]+', text)[:64]
    content = [i for i, t in enumerate(tokens) if len(t) >= 2 and t not in STOP]
    words = list(dict.fromkeys(tokens[i] for i in content))[:24]
    phrases = [' '.join(tokens[a:b + 1]) for a, b in zip(content, content[1:]) if b - a <= 2][:8]
    terms = list(dict.fromkeys(phrases + words))
    return ' OR '.join(f'"{t}"' for t in terms)


def _trim(text, chars):
    if len(text) <= chars:
        return text
    cut = text.rfind(' ', chars // 2, chars)
    return text[:cut if cut > 0 else chars].rstrip() + ' …'


class PackLibrary:
    """Installed packs under <data root>/packs. Damaged files are skipped and reported, never deleted."""

    def __init__(self, root):
        self.folder = Path(root) / 'packs'
        self.packs, self.problems = [], []
        self.reload()

    def close(self):
        for pack in self.packs:
            pack.close()
        self.packs = []

    def reload(self):
        self.close()
        self.problems = []
        if not self.folder.is_dir():
            return
        for path in sorted(self.folder.glob('*' + SUFFIX))[:64]:
            try:
                self.packs.append(Pack(path))
            except (OSError, ValueError):
                self.problems.append(path.name)

    def install(self, source, *, replace=False):
        candidate = Pack(source)
        try:
            candidate.check()
            ident = candidate.id
        finally:
            candidate.close()
        self.folder.mkdir(parents=True, exist_ok=True)
        target = self.folder / (ident + SUFFIX)
        if target.exists() and not replace:
            raise ValueError(f'The {ident} pack is already installed.')
        handle, temporary = tempfile.mkstemp(suffix='.tmp', dir=self.folder)
        os.close(handle)
        try:
            shutil.copyfile(source, temporary)
            if sha256(temporary) != sha256(source):
                raise ValueError('The pack changed while it was being copied.')
            Pack(temporary).close()
            self.close()
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        self.reload()
        return target

    def search(self, question, limit, chars):
        """Best passages across packs as citable excerpts labelled T<n> p.<page or passage>."""
        if limit < 1 or not self.packs:
            return []
        hits = sorted((hit for pack in self.packs for hit in pack.search(question, limit)), key=lambda h: h.score)[:limit]
        by_id = {pack.id: pack for pack in self.packs}
        numbers, result = {}, []
        for hit in hits:
            key = (hit.pack, hit.source)
            numbers.setdefault(key, len(numbers) + 1)
            source = by_id[hit.pack].sources[hit.source]
            result.append(Excerpt(f'T{numbers[key]} p.{hit.ordinal}', uuid.uuid5(uuid.NAMESPACE_URL, f'seneca-pack:{hit.pack}:{hit.source}').hex,
                                  f'{source["title"]} ({source["license"]})', hit.ordinal,
                                  f'Textbook · {hit.section} · {hit.kind} {hit.ordinal}', _trim(hit.text, chars)))
        return result


def merge(selected, textbook, budget=CONTEXT_BUDGET):
    """Student-selected excerpts keep priority; textbook passages fill the remaining context budget."""
    textbook = list(textbook)
    while textbook and len(context([*selected, *textbook])) > budget:
        textbook.pop()
    return [*selected, *textbook]


def default_root():
    from PySide6.QtCore import QStandardPaths
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)) / 'Seneca'
