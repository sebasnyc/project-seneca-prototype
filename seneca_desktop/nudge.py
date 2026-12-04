"""Deterministic local suggestions shared by Home and the companion."""
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from .daily_core import due_cards
from .school_core import free_slots, meetings

MOMENTS = {'before_class': 'Before class', 'after_class': 'After class',
           'deadline': 'Upcoming deadlines', 'review': 'Night review',
           'study_gap': 'Time to study', 'morning': 'Morning card', 'weekly': 'Weekly recap'}


@dataclass(frozen=True)
class Nudge:
    key: str
    kind: str
    text: str
    action_label: str
    action: str
    class_id: str | None = None
    ref: str | None = None


def night_time(settings):
    try:
        return time.fromisoformat(settings.get('night_review_time', '20:00'))
    except (TypeError, ValueError):
        return time(20)


def in_quiet_hours(settings, hour):
    start = settings.get('quiet_hours_start', 22)
    end = settings.get('quiet_hours_end', 8)
    return settings.get('quiet_hours_enabled', False) and (
        start <= hour < end if start < end else hour >= start or hour < end)


class NudgeEngine:
    def __init__(self, data, settings=None, state=None, *, focus=False, quiet=False):
        self.data = data
        self.settings = settings or {}
        self.state = dict(state) if isinstance(state, dict) else {}
        self.focus = focus
        self.quiet = quiet

    def roll(self, now):
        day = now.date().isoformat()
        if self.state.get('day') != day:
            self.state = {'day': day, 'shown': [], 'dismissals': 0, 'snoozed': {}}

    def available(self, now):
        self.roll(now)
        if self.quiet or self.focus or in_quiet_hours(self.settings, now.hour):
            return []
        data = self.data
        nearby = meetings(data, now-timedelta(minutes=15, seconds=1), now+timedelta(minutes=10, seconds=1))
        if any(event['start'] <= now < event['end'] for event in nearby):
            return []
        choices = []
        for event in nearby:
            start, end = event['start'], event['end']
            if now < start <= now+timedelta(minutes=10):
                minutes = max(1, int((start-now).total_seconds()/60 + .999))
                choices.append(Nudge('before:'+event['class']+start.isoformat(), 'before_class',
                                      f"{event['name']} starts in {minutes} min.", 'Get ready',
                                      'calendar', event['subject'], event['class']))
        captures = data.get('brain_notes', [])
        for event in reversed(nearby):
            start, end = event['start'], event['end']
            if end <= now <= end+timedelta(minutes=15):
                captured = any(row.get('origin') == 'capture' and row.get('subject') == event['subject']
                               and datetime.fromisoformat(row['created_at']) >= start for row in captures)
                if not captured:
                    choices.append(Nudge('after:'+event['class']+end.isoformat(), 'after_class',
                                          f"Capture what you learned in {event['name']}.", 'Capture',
                                          'capture', event['subject'], event['class']))
        if self.settings.get('reminders_enabled', True):
            tasks = sorted(data.get('tasks', []), key=lambda row: datetime.fromisoformat(row['due']))
            for task in tasks:
                deadline = datetime.fromisoformat(task['due']).astimezone(now.tzinfo)
                if (not task.get('done') and not task.get('deadline_cancelled') and task.get('remind', True)
                        and now <= deadline <= now+timedelta(hours=24)):
                    choices.append(Nudge(task['id'], 'deadline',
                                          f"{task['name']} is due {deadline:%a %I:%M %p}.", 'Open assignment',
                                          'assignment', task.get('subject'), task['id']))
        if now.time() >= night_time(self.settings) and self.review_count(now):
            choices.append(Nudge('review', 'review', 'You have cards due for review.', 'Start review', 'review'))
        gap = now+timedelta(minutes=5)
        limit = now+timedelta(minutes=30)
        reserved = any(not row.get('done') and datetime.fromisoformat(row['start']) < limit
                       and datetime.fromisoformat(row['end']) > now for row in data.get('school_blocks', []))
        if not reserved and data.get('subjects') and any(start <= gap and end-start >= timedelta(minutes=25)
                                                          for start, end in free_slots(data, now, days=1)):
            choices.append(Nudge('gap', 'study_gap', 'You have time for a 25-minute study block.',
                                  'Start study block', 'focus'))
        if now.weekday() == 6 and now.time() >= time(18):
            choices.append(Nudge('weekly', 'weekly', 'Your weekly recap is ready.', 'See recap', 'weekly'))
        if 6 <= now.hour < 12:
            choices.append(Nudge('morning', 'morning', 'Your study day at a glance.', 'Open Today', 'today'))
        enabled = self.settings.get('nudge_moments', {})
        snoozed = self.state.get('snoozed', {})
        return [item for item in choices if enabled.get(item.kind, True) and
                now.timestamp() >= snoozed.get(item.kind, 0)]

    def review_count(self, now):
        return len(due_cards(self.data, now))

    def top(self, now):
        return next(iter(self.available(now)), None)

    def due(self, now):
        choices = self.available(now)
        shown = self.state.get('shown', [])
        limit = self.settings.get('nudge_max', 3)
        if self.state.get('dismissals', 0) >= 2 or len(shown) >= max(0, min(5, limit)):
            return None
        return next((item for item in choices if item.key not in shown), None)

    def shown(self, item, now):
        self.roll(now)
        if item.key not in self.state['shown']:
            self.state['shown'] = self.state['shown'] + [item.key]

    def respond(self, item, now, dismiss=False):
        self.roll(now)
        if dismiss:
            self.state['dismissals'] += 1
            self.state['snoozed'] = {**self.state['snoozed'], item.kind: (now+timedelta(hours=1)).timestamp()}
        else:
            self.state['dismissals'] = 0
