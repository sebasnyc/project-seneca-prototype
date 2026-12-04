"""Forward-only application data revisions within the protected profile envelope."""

CURRENT = 4


def migrate(data):
    revision = data.get('student_data_revision', 0)
    if type(revision) is not int or not 0 <= revision <= CURRENT:
        raise ValueError('This profile needs a newer Seneca version.')
    if revision < 1:
        companion = data.get('companion')
        if not isinstance(companion, dict):
            companion = {}
        # 0.14.1 did not distinguish persisted defaults from intentional selections.
        for name in ('roaming', 'attention'):
            companion.setdefault(name, False)
        data['companion'] = companion
    if revision < 2:
        data.setdefault('nudge_state', {})
    if revision < 3:
        data.setdefault('capture_key', 'S')
    if revision < 4:
        data.setdefault('whats_new_dismissed', '')
    data['student_data_revision'] = CURRENT
    return data
