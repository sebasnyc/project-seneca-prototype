"""Local study summaries computed from saved class activity."""
from datetime import datetime, timedelta
from collections import Counter
from .school_core import meetings, aware
from .daily_core import due_cards


def streak(days, today):
    values = sorted({day for day in days if day <= today}, reverse=True)
    if not values or (today-values[0]).days > 2:
        return 0
    skips = [today-timedelta(days=1)] if (today-values[0]).days == 2 else []
    count = 1
    for newer, older in zip(values, values[1:]):
        gap = (newer-older).days
        if gap > 2 or (gap == 2 and skips and (skips[-1]-(newer-timedelta(days=1))).days < 7):
            break
        if gap == 2:
            skips.append(newer-timedelta(days=1))
        count += 1
    return count


def active_days(data, now):
    values = set()
    for stamp in [row.get('when') for row in data.get('sessions', []) if row.get('minutes', 0) > 0] + data.get('review_days', []):
        try:
            values.add(datetime.fromisoformat(stamp).astimezone(now.tzinfo).date())
        except (TypeError, ValueError):
            continue
    return values


def class_recap(data, records, subject):
    captures = sorted((note for note in data.get('brain_notes', []) if note.get('subject') == subject
                       and note.get('origin') == 'capture'), key=lambda row: row['created_at'], reverse=True)[:3]
    chats = [row for row in records if row['state'].get('subject_id') == subject and row['state'].get('messages')]
    recent = max(chats, key=lambda row: row['updated'], default=None)
    lines = [note['title']+((' · '+note['body'].splitlines()[0][:110]) if note['body'].strip() else '') for note in captures]
    if recent is not None:
        first_question = next((row['content'] for row in recent['state']['messages'] if row['role']=='user'), '')
        lines.append('Chat · '+recent['title']+((' · ' + first_question.splitlines()[0][:110]) if first_question.strip() else ''))
    return '\n'.join(lines) or 'No recent captures or chat for this class.'


def morning(data, now):
    start = datetime.combine(now.date(), datetime.min.time()).astimezone()
    end = datetime.combine(now.date()+timedelta(days=1), datetime.min.time()).astimezone()
    classes = meetings(data, start, end)
    deadline = min((task for task in data.get('tasks', []) if not task.get('done') and not task.get('deadline_cancelled')
                    and aware(task['due']) >= now), key=lambda row: aware(row['due']), default=None)
    return {
        'classes': [f"{entry['start'].astimezone():%H:%M} · {entry['name']}" for entry in classes],
        'deadline': deadline['name']+' · '+aware(deadline['due']).astimezone().strftime('%a %H:%M') if deadline else '',
        'due': len(due_cards(data, now)),
    }


def weekly(data, now):
    since = datetime.combine(now.date()-timedelta(days=6), datetime.min.time()).astimezone()
    attempts = [row for row in data.get('attempts', []) if aware(row['when']) >= since]
    sessions = [row for row in data.get('sessions', []) if aware(row['when']) >= since and row.get('minutes',0)>0]
    solved = {(row['deck'], row['item']) for row in attempts if row.get('match')}
    counts = Counter()
    for row in sessions:
        if row.get('subject'):
            counts[row['subject']] += row['minutes']
    classes = {row['id']: row['name'] for row in data.get('subjects', [])}
    first = next((classes[key] for key, _ in counts.most_common() if key in classes), '')
    due = len(due_cards(data, now))
    suggestion = f'Start with {due} due review cards.' if due else 'Set aside one 25-minute study block for next week.'
    return len(solved), len(sessions), first, suggestion
