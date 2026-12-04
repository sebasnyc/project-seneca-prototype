"""Acceptance test against a disposable Supabase project."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from isolation import call, rpc, success
from seneca_desktop.study_sync import StudyStore, content


class FixtureProtection:
    """Deterministic stand-in for platform encryption in the headless sync test."""
    def encrypt(self, value):
        return bytes(byte ^ 0xAC for byte in value)

    decrypt = encrypt


def write(token, record, version, title, operation=None, *, deleted=False):
    return rpc(token, 'seneca_study_write', {
        'record_id': record, 'operation_id': operation or str(uuid4()),
        'base_version': version, 'item_kind': 'note',
        'payload': {} if deleted else content('note', title, 'Private study text'),
        'tombstone': deleted,
    })


def main():
    owners, tokens = [], []
    try:
        for _ in range(2):
            account = {'email': f'seneca-study-{uuid4()}@example.com', 'password': str(uuid4())}
            owners.append(success('/auth/v1/admin/users', admin=True,
                                  payload={**account, 'email_confirm': True})['id'])
            session = success('/auth/v1/token?grant_type=password', payload=account)
            tokens.append(session['access_token'])
        owner, (alice, bob) = owners[0], tokens
        record = str(uuid4())
        other_record = str(uuid4())
        write(alice, record, 0, 'Original')
        write(bob, other_record, 0, 'Bob’s note')
        assert success(f'/rest/v1/study_items?id=eq.{record}', token=bob) == []
        assert success(f'/rest/v1/study_items?id=eq.{other_record}', token=alice) == []
        assert [row['id'] for row in rpc(bob, 'seneca_study_pull', {})] == [other_record]
        assert call('/rest/v1/study_items')[0] in (401, 403)
        assert call('/rest/v1/study_items', token=bob, method='POST',
                    payload={'id': str(uuid4()), 'user_id': owner})[0] in (401, 403)
        titles = success('/rest/v1/study_items?select=id,title:data-%3E%3Etitle', token=alice)
        assert titles == [{'id': record, 'title': 'Original'}]

        with TemporaryDirectory() as temp:
            path = Path(temp) / 'cloud.sqlite3'
            store = StudyStore(path, FixtureProtection())
            assert not store.active(owner)
            store.enable(owner)

            def transport(name, args):
                return rpc(alice, name, args)

            store.sync(owner, transport)
            assert store.records(owner)[0]['data']['title'] == 'Original'
            assert store.records(owners[1]) == []
            store.enqueue(owner, record, 1, 'note', content('note', 'Offline draft A', 'Private study text'))
            store.enqueue(owner, record, 1, 'note', content('note', 'Offline draft B', 'Private study text'))
            assert store.records(owner)[0]['pending']
            assert b'Private study text' not in path.read_bytes()

            web_op = str(uuid4())
            write(alice, record, 1, 'Website edit', web_op)
            assert 'conflict' in store.sync(owner, transport)
            rows = {row['id']: row for row in store.records(owner)}
            assert len(rows) == 2 and rows[record]['data']['title'] == 'Website edit'
            copy = next(row for row in rows.values() if row['id'] != record)
            assert copy['conflict_of'] == record and copy['data']['title'] == 'Offline draft B'
            assert copy['version'] == 2
            assert write(alice, record, 1, '', deleted=True)['outcome'] == 'delete_skipped'
            assert write(alice, record, 2, 'Later website edit')['version'] == 3
            replay = write(alice, record, 1, 'Website edit', web_op)
            assert replay['version'] == 2 and replay['item']['version'] == 3
            tombstone = write(alice, record, 3, '', deleted=True)['item']
            assert tombstone['deleted_at'] and tombstone['data'] == {}
            store.sync(owner, transport)
            assert [row['id'] for row in store.records(owner)] == [copy['id']]

        success('/auth/v1/admin/users/' + owner, admin=True, method='DELETE')
        owners.remove(owner)
        assert call('/rest/v1/rpc/seneca_study_pull', token=alice, payload={})[0] in (401, 403)
        print('Shared study acceptance passed: account isolation, offline replay, conflicts, export query, and deletion.')
    finally:
        for owner in owners:
            success('/auth/v1/admin/users/' + owner, admin=True, method='DELETE')


if __name__ == '__main__':
    main()
