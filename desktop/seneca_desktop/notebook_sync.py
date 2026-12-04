"""Merge notebook records over the existing encrypted revision DAG."""
from collections import deque
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from .backup_core import clean_data, encode, merge, read_backup
from .brain_core import drafts, graph_nodes
from .profile import MAX_BYTES

NOTE_FIELDS = {'brain_notes', 'brain_note_drafts', 'brain_editor_draft', 'brain_assets', 'knowledge_links'}


def common_revision(folder, local, incoming, password):
    """Use the closest unambiguous retained common ancestor, even across forks."""
    from .pilot_core import EMPTY_REVISION, SYNC_NAME

    records = {}
    for path in Path(folder).iterdir():
        match = SYNC_NAME.fullmatch(path.name)
        if match and path.is_file() and not path.is_symlink():
            records[match[1]] = (path, match[2].split('-'))

    def ancestors(identity):
        todo = deque([(identity, 0)])
        visited = {}
        while todo:
            rev, depth = todo.popleft()
            if rev not in records or rev in visited:
                continue
            visited[rev] = depth
            todo.extend((parent, depth + 1) for parent in records[rev][1] if parent != EMPTY_REVISION)
        return visited

    left, right = ancestors(local), ancestors(incoming)
    shared = left.keys() & right.keys()
    if shared:
        ordered = sorted((max(left[i], right[i]), left[i] + right[i], i) for i in shared)
        if len(ordered) == 1 or ordered[0][:2] != ordered[1][:2]:
            return read_backup(str(records[ordered[0][2]][0]), password)
    return None


def note_rows(workspace):
    saved = drafts(workspace)
    return {note['id']: (note, saved.get(note['id'])) for note in workspace['brain_notes']}


def other_fields(profile):
    workspace = {key: value for key, value in profile['workspace'].items() if key not in NOTE_FIELDS}
    chat = {'records': [{k: v for k, v in record.items() if k != 'updated'}
                         for record in profile['chat_library']['records']
                         if any(record['state'].get(key) for key in ('entries', 'messages', 'draft', 'source_ids'))]}
    return (workspace, chat, profile['note_draft'])


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def merge_notes(existing, imported, ancestor=None):
    """Keep stable IDs for independent edits, and a separate note for each conflicting version."""
    local = clean_data(existing)
    remote = clean_data(imported)
    base = clean_data(ancestor or {})
    left, right, before = (note_rows(p['workspace']) for p in (local, remote, base))
    outside = [other_fields(p) for p in (local, remote, base)]
    remap = {}
    if outside[0] == outside[2]:
        prepared = deepcopy({**existing, **remote})
    elif outside[1] in (outside[0], outside[2]):
        prepared = deepcopy({**existing, **local})
    else:
        # Keep the established copy-on-merge strategy for unrelated student
        # data. Use its remapped course, chat and source IDs for incoming notes.
        prepared, remap = merge(existing, imported, sync=True)
    workspace = prepared['workspace']
    converted = {n['id']: n for n in workspace['brain_notes']}
    rows, draft_rows, conflicts, note_remap = {}, {}, [], {}
    occupied = {(n['title'].casefold(), n.get('subject'), n.get('folder', ''))
                for n, _ in [*left.values(), *right.values()]}
    emitted = set()

    def keep(pair, original, *, incoming=False, conflict=False):
        if pair is None:
            return
        raw, draft = pair
        copy = deepcopy(converted.get(remap.get(original), raw) if incoming and pair is right.get(original) else raw)
        identity = original
        if conflict:
            identity = digest(['note conflict', original, pair])
            if identity in left or identity in right or identity in emitted:
                note_remap[original] = identity
                return
            suffix = ' (conflict)'
            title = raw['title'][:120-len(suffix)] + suffix
            scope = (copy.get('subject'), copy.get('folder', ''))
            number = 1
            while (title.casefold(), *scope) in occupied:
                number += 1
                suffix = f' (conflict) {number}'
                title = raw['title'][:120-len(suffix)] + suffix
            occupied.add((title.casefold(), *scope))
            copy.update(title=title, conflict_of=original)
            for interpretation in copy['interpretations']:
                interpretation['id'] = digest([identity, interpretation['id']])
            # The normal-title note remains the wikilink target.
            copy.pop('aliases', None)
            copy.pop('link_paths', None)
            conflicts.append(title)
        copy['id'] = identity
        rows[identity] = copy
        emitted.add(identity)
        if draft is not None:
            draft_rows[identity] = deepcopy(draft)
        if incoming:
            note_remap[original] = identity

    for identity in dict.fromkeys([*left, *right, *before]):
        a, b, old = left.get(identity), right.get(identity), before.get(identity)
        if a == b or b == old:
            keep(a, identity)
        elif a == old:
            keep(b, identity, incoming=True)
        elif a is None or b is None:
            # Deletion racing an edit: keep the edited note, and keep a named
            # copy of the pre-edit contents from the shared encrypted revision.
            keep(a or b, identity, incoming=a is None)
            keep(old, identity, incoming=a is None, conflict=True)
        else:
            keep(a, identity)
            keep(b, identity, incoming=True, conflict=True)

    note_remap = {**{identity:identity for identity in right if identity in rows}, **note_remap}
    workspace['brain_notes'] = list(rows.values())
    workspace.pop('brain_editor_draft', None)
    workspace['brain_note_drafts'] = draft_rows
    assets = {**local['workspace'].get('brain_assets', {}), **remote['workspace'].get('brain_assets', {})}
    if assets:
        workspace['brain_assets'] = assets

    subjects = {s['id']: {t['id'] for t in s['topics']} for s in workspace['subjects']}
    docs = {doc['id'] for doc in workspace['documents']}
    for note in rows.values():
        if note.get('subject') not in subjects:
            note['subject'] = None
        if note.get('topic') not in subjects.get(note.get('subject'), ()):
            note['topic'] = None
        note['source_ids'] = [ident for ident in note['source_ids'] if ident in docs]
    by_import = {remap[i]: note_remap.get(i, i) for i in right if i in remap}
    for record in workspace.get('school_captures', []):
        record['note'] = by_import.get(record['note'], record['note'])
    for chat in prepared['chat_library']['records']:
        identity = chat['state'].get('brain_note_id')
        if identity in by_import:
            chat['state']['brain_note_id'] = by_import[identity]
    all_nodes = {node['id'] for node in graph_nodes(workspace)}
    edges = {}
    used_edges = set()
    side_edges = [{e['id']:e for e in p['workspace']['knowledge_links']} for p in (local, remote, base)]
    local_edges, remote_edges, base_edges = side_edges
    for side, mapping, other in ((local_edges, {}, remote_edges), (remote_edges, remap | note_remap, local_edges)):
        for edge in side.values():
            if edge == base_edges.get(edge['id']) and edge['id'] not in other:
                continue  # An unchanged link was explicitly deleted on the other device.
            a, b = (mapping.get(edge[k], edge[k]) for k in ('from_id','to_id'))
            kind = edge['kind']
            topology = (kind, a, b) if kind == 'prerequisite' else (kind, *sorted((a,b)))
            if a not in all_nodes or b not in all_nodes or a == b or topology in edges:
                continue
            identity = edge['id'] if edge['id'] not in used_edges else digest(topology)
            edges[topology] = {**edge, 'id':identity, 'from_id':a, 'to_id':b}
            used_edges.add(identity)
    workspace['knowledge_links'] = list(edges.values())

    # Validate references and capacity before writing anywhere. Over-limit
    # merges leave both the untouched local profile and encrypted remote file.
    encode(prepared)
    if len(json.dumps({'schema':2,'data':prepared},ensure_ascii=False).encode()) > MAX_BYTES:
        raise ValueError('Combined notes exceed protected storage. Both devices and the shared revision still have their copies.')
    return prepared, conflicts
