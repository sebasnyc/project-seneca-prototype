"""Offline Markdown notebook. SQLite indexes stay in memory inside the protected session."""
from collections import Counter, defaultdict
from functools import lru_cache
import base64
import hashlib
from io import BytesIO
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import sqlite3
from urllib.parse import unquote
import zipfile

from .brain_core import new_note
from .profile import MAX_BYTES
from .tool_files import identity, parent_guard, regular, selected_path

NOTE_LIMIT = 5000
BODY_LIMIT = 40000
IMAGE_LIMIT = 2 * 1024 * 1024
TAGS = re.compile(r'(?<![\w/#])#([\w\-/]+)', re.UNICODE)
IMAGE = re.compile(r'!?\[\[([^\]\n]+)\]\]|!\[([^\]\n]*)\]\(<?([^\n)>]+)>?\)')
ASSET = re.compile(r'seneca-image:([0-9a-f]{64})')
IMAGE_TYPES = {'.png': 'png', '.jpg': 'jpeg', '.jpeg': 'jpeg', '.webp': 'webp', '.gif': 'gif'}
PAGE_BYTES = BODY_LIMIT * 4 + 3
CODE_RANGES = re.compile(
    r'(?ms)^ {0,3}(?P<fence>`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}(?P=fence)[ \t]*(?:\n|$)|\Z)'
    r'|(?P<ticks>`+)[^`\n]+(?P=ticks)'
)


def transform_markup(body, transform):
    """Apply a markup transformation outside code examples."""
    cursor, result = 0, []
    for code in CODE_RANGES.finditer(body):
        result.append(transform(body[cursor:code.start()]))
        result.append(code[0])
        cursor = code.end()
    result.append(transform(body[cursor:]))
    return ''.join(result)



def folder_path(value):
    if not isinstance(value, str) or len(value) > 480:
        raise ValueError('Use a folder path up to 480 characters.')
    parts = [part.strip() for part in value.replace('\\', '/').split('/') if part.strip()]
    if any(part.endswith('.') or len(part) > 100 or any(ord(c) < 32 or c in ':<>|?*"[]' for c in part)
           or re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?', part)
           for part in parts):
        raise ValueError('Use ordinary folder names separated by / .')
    return '/'.join(parts)


@lru_cache(maxsize=512)
def inline_tags(body):
    lines = CODE_RANGES.sub('', body)
    tags = {tag.casefold() for tag in TAGS.findall(lines)}
    if lines.startswith('---\n') and '\n---' in lines[4:]:
        frontmatter = lines[4:].split('\n---', 1)[0]
        match = re.search(r'(?m)^tags:[ \t]*([^\n]*)(\n(?:[ \t]*- [^\n]+\n?)*)', frontmatter)
        if match:
            inline, block = match.groups()
            for item in re.split(r'[,\n]', inline.strip('[] ') + block):
                tag = item.strip().removeprefix('- ').strip(' \'"#').casefold()
                if tag:
                    tags.add(tag)
    return tags


def note_tags(note):
    return {tag.casefold().lstrip('#') for tag in note.get('tags', []) if tag.strip('#')} | inline_tags(note['body'])


def note_path(note):
    return '/'.join(filter(None, (note.get('folder'), note['title'])))


class NoteIndex:
    def __init__(self):
        self.db = sqlite3.connect(':memory:')
        self.db.executescript('''
            CREATE TABLE notes (rowid INTEGER PRIMARY KEY, id TEXT UNIQUE, subject TEXT, folder TEXT,
                                title TEXT, body TEXT, tags TEXT, updated TEXT);
            CREATE VIRTUAL TABLE search USING fts5(title, body, tags, content='notes', content_rowid='rowid',
                                                     tokenize='unicode61 remove_diacritics 2');
            CREATE TABLE tags (note_id TEXT, tag TEXT, PRIMARY KEY(note_id, tag));
            CREATE TRIGGER notes_insert AFTER INSERT ON notes BEGIN
                INSERT INTO search(rowid,title,body,tags) VALUES (new.rowid,new.title,new.body,new.tags);
            END;
            CREATE TRIGGER notes_delete AFTER DELETE ON notes BEGIN
                INSERT INTO search(search,rowid,title,body,tags) VALUES ('delete',old.rowid,old.title,old.body,old.tags);
            END;
            CREATE TRIGGER notes_update AFTER UPDATE ON notes BEGIN
                INSERT INTO search(search,rowid,title,body,tags) VALUES ('delete',old.rowid,old.title,old.body,old.tags);
                INSERT INTO search(rowid,title,body,tags) VALUES (new.rowid,new.title,new.body,new.tags);
            END;
        ''')
        self.rows = {}
        self.records = {}

    def refresh(self, data):
        drafts = data.get('brain_note_drafts', {})
        records = {note['id']: note for note in data.get('brain_notes', [])}
        rows = {}
        with self.db:
            for identity in self.rows.keys() - records.keys():
                self.db.execute('DELETE FROM notes WHERE id=?', (identity,))
                self.db.execute('DELETE FROM tags WHERE note_id=?', (identity,))
            for identity, note in records.items():
                draft = drafts.get(identity, {})
                tags = tuple(sorted(note_tags(note)))
                row = (note.get('subject'), note.get('folder', ''), note['title'] + ('\n' + draft['title'] if draft.get('title') else ''),
                       note['body'] + ('\n' + draft['body'] if draft.get('body') else ''), tags, note['updated_at'])
                rows[identity] = row
                if row == self.rows.get(identity):
                    continue
                self.db.execute('''INSERT INTO notes(id,subject,folder,title,body,tags,updated) VALUES (?,?,?,?,?,?,?)
                                ON CONFLICT(id) DO UPDATE SET subject=excluded.subject, folder=excluded.folder,
                                title=excluded.title, body=excluded.body, tags=excluded.tags, updated=excluded.updated''',
                                (identity, *row[:4], ' '.join(tags), row[5]))
                self.db.execute('DELETE FROM tags WHERE note_id=?', (identity,))
                self.db.executemany('INSERT INTO tags VALUES (?,?)', ((identity, tag) for tag in tags))
        self.rows, self.records = rows, records

    def search(self, query='', subject=None, folder=None, *, limit=NOTE_LIMIT, any_word=False):
        tags = [] if any_word else TAGS.findall(query)
        query = query if any_word else TAGS.sub(' ', query)
        words = re.findall(r'[^\W_]+', query, re.UNICODE)[:32]
        clauses, params = [], []
        joined = 'notes JOIN search ON search.rowid=notes.rowid' if words else 'notes'
        if words:
            clauses.append('search MATCH ?')
            params.append((' OR ' if any_word else ' AND ').join(f'"{word}"*' for word in words))
        if subject is not None:
            clauses.append('subject=?')
            params.append(subject)
        if folder is not None:
            clauses.append('(folder=? OR substr(folder,1,?)=?)')
            params.extend((folder, len(folder)+1, folder+'/'))
        for tag in tags:
            clauses.append('EXISTS(SELECT 1 FROM tags WHERE note_id=notes.id AND tag=?)')
            params.append(tag.casefold())
        where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
        order = 'bm25(search, 7, 1, 4), ' if words else ''
        return [self.records[r[0]] for r in self.db.execute(
            f'SELECT id FROM {joined}{where} ORDER BY {order}updated DESC,id LIMIT ?', (*params, limit))]


def image_format(raw):
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    if raw.startswith(b'\xff\xd8\xff'):
        return 'jpeg'
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
        return 'webp'
    if raw[:6] in (b'GIF87a', b'GIF89a'):
        return 'gif'
    raise ValueError('Use a PNG, JPEG, WebP or GIF image.')


def insert_asset(assets, raw):
    if len(raw) > IMAGE_LIMIT:
        raise ValueError('Use an image up to 2 MiB.')
    kind = image_format(raw)
    identity = hashlib.sha256(raw).hexdigest()
    assets[identity] = {'kind': kind, 'data': base64.b64encode(raw).decode('ascii')}
    return f'seneca-image:{identity}'


def clean_assets(value):
    if not isinstance(value, dict):
        raise ValueError('Invalid notebook attachments.')
    output = {}
    size = 0
    for identity, asset in value.items():
        encoded = asset['data']
        size += len(encoded)
        if size > MAX_BYTES or len(encoded) > (IMAGE_LIMIT + 2)//3*4:
            raise ValueError('Notebook attachments exceed storage limits.')
        raw = base64.b64decode(encoded, validate=True)
        if hashlib.sha256(raw).hexdigest() != identity or image_format(raw) != asset['kind']:
            raise ValueError('A notebook attachment did not pass validation.')
        output[identity] = asset
    return output


def read_vault(root, files=None):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Choose a local vault folder.')
    notes, images = [], {}
    size = 0
    for path in files if files is not None else sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if any(part.startswith('.') for part in relative.parts):
            continue
        extension = path.suffix.lower()
        if extension not in {'.md', '.markdown', '.txt', *IMAGE_TYPES} or not path.is_file():
            continue
        # Open through the same no-symlink anchored reader used by protected backups.
        chosen = selected_path(str(path), extensions={extension})
        with parent_guard(chosen) as guard:
            with os.fdopen(guard.read_fd(chosen.name), 'rb') as stream:
                before = os.fstat(stream.fileno())
                regular(before)
                body = stream.read((PAGE_BYTES if extension not in IMAGE_TYPES else IMAGE_LIMIT) + 1)
                if identity(before) != identity(os.fstat(stream.fileno())):
                    raise ValueError(f'{relative.name} changed during import.')
        size += len(body)
        if size > MAX_BYTES:
            raise ValueError('Choose a smaller vault. This import has not written any notes.')
        if extension in IMAGE_TYPES:
            if len(body) > IMAGE_LIMIT:
                raise ValueError(f'{relative.name}: image exceeds 2 MiB.')
            images[relative.as_posix()] = body
        else:
            if len(notes) >= NOTE_LIMIT or len(body) > PAGE_BYTES:
                raise ValueError('This vault exceeds the notebook limit. Nothing was imported.')
            # Normalize editor line endings at import so CRLF frontmatter parses
            # the same way as LF, including before opening the note.
            markdown = body.decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n')
            notes.append((relative, markdown))
    if not notes:
        raise ValueError('This selection has no Markdown notes.')
    return notes, images


def add_vault(data, entries, images, subject=None):
    existing = data.get('brain_notes', [])
    if len(existing) + len(entries) > NOTE_LIMIT:
        raise ValueError(f'A notebook can hold up to {NOTE_LIMIT:,} notes.')
    assets = dict(data.get('brain_assets', {}))
    names = defaultdict(list)
    for path in images:
        names[PurePosixPath(path).name.casefold()].append(path)
    batch = {'brain_notes': []}
    titles = defaultdict(set)
    from .brain_core import old_titles
    for n in existing:
        if n.get('subject') == subject:
            titles[n.get('folder', '')].update(value.casefold() for value in (n['title'], *old_titles(n)))
    for path, body in entries:
        folder = folder_path(path.parent.as_posix()) if path.parent.parts else ''
        title = path.stem
        suffix = 1
        taken = titles[folder]
        while title.casefold() in taken:
            suffix += 1
            title = f'{path.stem[:103]} (import {suffix})'

        def attach(match):
            wiki, alt, url = match.groups()
            ref = unquote((url or wiki.split('|')[0]).strip().replace('\\', '/'))
            if PurePosixPath(ref).suffix.lower() not in IMAGE_TYPES or ':' in ref:
                return match[0]
            candidates = names[PurePosixPath(ref).name.casefold()]
            probes = (posixpath.normpath(posixpath.join(folder, ref)), ref.lstrip('/'))
            chosen = next((probe for probe in probes if probe in images), None)
            chosen = chosen or (candidates[0] if len(candidates) == 1 else None)
            if not chosen or (wiki and not match[0].startswith('!')):
                return match[0]
            return f'![{alt or "Image"}]({insert_asset(assets, images[chosen])})'

        note = new_note({}, title, transform_markup(body, lambda chunk: IMAGE.sub(attach, chunk)), subject, origin='import', folder=folder)
        batch['brain_notes'].append(note)
        taken.add(title.casefold())
        if title != path.stem:
            note['aliases'] = [path.stem]
    return batch['brain_notes'], assets


def markdown_archive(data):
    """Write Markdown at portable paths with relative image links and collision-safe filenames."""
    import json
    from .brain_core import LINK, link_index, resolve_link

    used = set()
    notes = data.get('brain_notes', [])
    index = link_index(notes)
    titles = Counter(note['title'].casefold() for note in notes)
    filenames = {}
    for note in notes:
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', note['title']).rstrip('. ') or 'Untitled'
        if re.match(r'(?i)^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)', name):
            name = '_' + name
        base = '/'.join(filter(None, (note.get('folder'), name)))
        dest = base + '.md'
        if dest.casefold() in used:
            dest = f'{base} ({note["id"][:8]}).md'
        used.add(dest.casefold())
        filenames[note['id']] = dest

    stream = BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for identity, asset in data.get('brain_assets', {}).items():
            bundle.writestr(f'_attachments/{identity}.{asset["kind"]}', base64.b64decode(asset['data']))
        for note in notes:
            drafts = data.get('brain_note_drafts', {})
            folder = note.get('folder', '')
            path = filenames[note['id']]
            draft = drafts.get(note['id'])
            body = note['body']
            if note.get('capture_image'):
                from .capture_core import capture_image_bytes
                captured = f'_attachments/capture-{note["id"]}.jpeg'
                bundle.writestr(captured, capture_image_bytes(note['capture_image']))
                body += '\n\n![Saved capture](' + posixpath.relpath(captured, folder or '.') + ')'
            rows = [(path, body)]
            if draft:
                stem = path.removesuffix('.md')
                draft_path = stem + ' (draft).md'
                if draft_path.casefold() in used:
                    draft_path = f'{stem} (draft {note["id"][:8]}).md'
                used.add(draft_path.casefold())
                rows.append((draft_path, draft['body']))
            for path, body in rows:
                def wiki_url(match):
                    token, *label = match[1].split('|', 1)
                    orig, sep, heading = token.partition('#')
                    target = resolve_link(notes, token, note.get('subject'), index=index, folder=folder)
                    if not target:
                        return match[0]
                    exported = filenames[target['id']].removesuffix('.md')
                    old_path = note_path(target)
                    # A cross-course title can be unique in Seneca yet ambiguous in one ZIP.
                    if exported == old_path and titles[target['title'].casefold()] == 1:
                        return match[0]
                    if orig == exported:
                        return match[0]
                    return f'[[{exported}{sep}{heading}|{label[0] if label else orig}]]'

                def image_url(match):
                    identity = match[1]
                    asset = data.get('brain_assets', {}).get(identity)
                    return posixpath.relpath(f'_attachments/{identity}.{asset["kind"]}', folder or '.') if asset else match[0]

                body = transform_markup(body, lambda chunk: ASSET.sub(image_url, LINK.sub(wiki_url, chunk)))
                if note.get('tags'):
                    # YAML list of quoted strings; merge into an existing frontmatter block.
                    tags = ', '.join(json.dumps(t, ensure_ascii=False) for t in sorted(note_tags(note)))
                    if body.startswith('---\n') and '\n---' in body[4:]:
                        frontmatter, rest = body[4:].split('\n---', 1)
                        frontmatter = re.sub(r'(?m)^tags:[^\n]*(?:\n[ \t]*- [^\n]+)*\n?', '', frontmatter)
                        body = f'---\n{frontmatter.rstrip()}\ntags: [{tags}]\n---{rest}'
                    else:
                        body = f'---\ntags: [{tags}]\n---\n\n{body}'
                bundle.writestr(path, body.encode('utf-8'))
    return stream.getvalue()
