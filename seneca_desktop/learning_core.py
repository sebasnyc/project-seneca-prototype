"""Local evidence, study recommendations and authored concept simulations."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import math
import re

from .daily_core import instant, review_queue
from .document_core import Excerpt

STOP = set('about after also answer and are can could does for from have how into its more most only over should than that the their them then there these they this those through under use was were what when where which who will with would your you'.split())


def terms(value):
    return [w for w in re.findall(r'[^\W_]+', value.casefold()) if len(w) >= 2 and w not in STOP]


def sources(data):
    rows = []
    for note in data.get('brain_notes', []):
        rows.append({**note, 'name': note['title'], 'pages': [{'number': 1, 'label': 'Note', 'text': note['body']}]})
    rows.extend(data.get('documents', []))
    return rows


class PassageIndex:
    def __init__(self, records):
        self.passages = []
        self.postings = defaultdict(dict)
        for record in records:
            identity = record['id']
            for page in record['pages']:
                for start in range(0, len(page['text']), 1000):
                    content = page['text'][start:start+1150]
                    words = Counter(terms(content))
                    if not words:
                        continue
                    # Snapshot references are stable across searches of the same passage.
                    digest = hashlib.sha256(f"{identity}:{page['number']}:{start}:{content}".encode()).hexdigest()[:8]
                    cite = f"D{digest} p.{page['number']}"
                    excerpt = Excerpt(cite, identity, record['name'], page['number'], f"{page['label']} · passage {start//1000+1}", content)
                    index = len(self.passages)
                    self.passages.append((excerpt, record.get('subject')))
                    for word, count in words.items():
                        self.postings[word][index] = count

    def search(self, query, limit=6):
        scores = Counter()
        for word in set(terms(query)):
            matches = self.postings.get(word, {})
            weight = math.log1p(len(self.passages) / max(1, len(matches)))
            for index, count in matches.items():
                scores[index] += weight * (1 + math.log(count))
        return [self.passages[index][0] for index, _ in sorted(scores.items(), key=lambda row: (-row[1], row[0]))[:limit]]

    def connections(self, dismissed, limit=24):
        pairs = {}
        for word, postings in self.postings.items():
            if len(word) < 5 or not 2 <= len(postings) <= 18:
                continue
            indices = list(postings)
            for position, a in enumerate(indices):
                left, course = self.passages[a]
                if course is None:
                    continue
                for b in indices[position+1:]:
                    right, other = self.passages[b]
                    pair = tuple(sorted((left.document, right.document)))
                    if other and course != other and pair not in dismissed:
                        pairs.setdefault((a, b), set()).add(word)
        result = []
        for (a, b), words in sorted(pairs.items(), key=lambda row: (-len(row[1]), row[0])):
            if len(words) < 2:
                break
            left, right = self.passages[a][0], self.passages[b][0]
            pair = tuple(sorted((left.document, right.document)))
            if pair in dismissed:
                continue
            dismissed.add(pair)
            result.append((left, right, sorted(words), pair))
            if len(result) >= limit:
                break
        return result


def learning_gaps(data, subject=None, topic=None):
    decks = {d['id']: d for d in data.get('decks', [])}
    events = defaultdict(list)
    for attempt in data.get('attempts', []):
        deck = decks.get(attempt.get('deck'))
        if (deck and deck['kind'] == 'quiz' and deck.get('key_reviewed') and attempt.get('key_reviewed')
                and (subject is None or subject == deck.get('subject'))
                and (topic is None or topic == deck.get('topic'))):
            events[(deck['id'], attempt['item'])].append(attempt)
    result = []
    for (identity, index), attempts in events.items():
        recent = sorted(attempts, key=lambda a: datetime.fromisoformat(a['when']))[-5:]
        misses = sum(not a['match'] for a in recent)
        if misses and not recent[-1]['match']:
            deck = decks[identity]
            result.append({'deck': identity, 'index': index, 'topic': deck.get('topic'),
                           'question': deck['items'][index]['question'], 'misses': misses,
                           'attempts': len(recent), 'last': recent[-1]['when']})
    return sorted(result, key=lambda row: (row['misses'], datetime.fromisoformat(row['last'])), reverse=True)


def course_path(data, subject, minutes, now=None):
    from .school_core import meetings
    now = instant(now)
    course = next((s for s in data['subjects'] if s['id'] == subject), None)
    if not course:
        return []
    topics = {t['id']: t for t in course['topics']}
    if not topics:
        return []
    from datetime import timedelta
    upcoming = meetings(data, now, now+timedelta(minutes=minutes))
    if upcoming:
        minutes = min(minutes, max(0, int((upcoming[0]['start']-now).total_seconds()//60)))
    if minutes < 5:
        return []
    prerequisites = defaultdict(set)
    for edge in data.get('knowledge_links', []):
        if edge['kind'] == 'prerequisite' and edge['from_id'] in topics and edge['to_id'] in topics:
            prerequisites[edge['to_id']].add(edge['from_id'])
    gaps = Counter()
    for row in learning_gaps(data, subject):
        gaps[row['topic']] += row['misses']
    due = Counter()
    decks = {d['id']: d for d in data.get('decks', []) if d.get('subject') == subject}
    for row in review_queue(data, now, 50):
        if row['deck'] in decks and not row['new']:
            due[decks[row['deck']].get('topic')] += 1
    deadlines = {}
    for task in data['tasks']:
        if task.get('topic') in topics and not task.get('done'):
            deadline = datetime.fromisoformat(task['due'])
            deadlines[task['topic']] = min(deadlines.get(task['topic'], deadline), deadline)
    priority = {identity: i for i, identity in enumerate(course.get('learning_order', []))}
    original = {identity: i for i, identity in enumerate(topics)}
    chosen = []
    while topics and minutes >= 5:
        available = [identity for identity in topics if not prerequisites[identity].intersection(topics)]
        if not available:
            break
        def rank(identity):
            deadline = deadlines.get(identity)
            return (0 if deadline and deadline <= now+timedelta(days=1) else 1,
                    priority.get(identity, len(priority)), -gaps[identity], -due[identity], original[identity])
        identity = min(available, key=rank)
        topic = topics.pop(identity)
        step = min(15, minutes)
        why = []
        if deadlines.get(identity):
            why.append('deadline '+deadlines[identity].astimezone().strftime('%b %d'))
        if gaps[identity]:
            why.append(f'{gaps[identity]} recent reviewed-key misses')
        if due[identity]:
            why.append(f'{due[identity]} reviews due')
        if prerequisites[identity]:
            why.append('after linked prerequisites')
        chosen.append({'topic': identity, 'name': topic['name'], 'minutes': step,
                       'why': ', '.join(why) or 'course sequence'})
        minutes -= step
    return chosen


LABS = {
    'Linear functions': ('Slope', 'Intercept', 'x', (2., 1., 3.), 'y = mx + b'),
    'Binomial probability': ('Trials (1–100)', 'Success probability (0–1)', 'Successes', (5., .5, 3.), 'Probability of exactly k successes'),
    'Projectile motion': ('Initial speed (m/s)', 'Angle (degrees)', 'Time (seconds)', (15., 45., 1.), 'Position with gravity 9.81 m/s²'),
}


def simulate(name, a, b, c):
    if any(not math.isfinite(x) or abs(x)>10000 for x in (a, b, c)):
        raise ValueError('Use finite inputs with magnitude up to 10,000.')
    if name == 'Linear functions':
        xy = [(x, a*x+b) for x in (c+i/2 for i in range(-12, 13))]
        return f'y = {a*c+b:.5g}', xy, 'x', 'y', xy[12]
    if name == 'Binomial probability':
        if a != int(a) or c != int(c) or not 1 <= a <= 100 or not 0 <= b <= 1 or not 0 <= c <= a:
            raise ValueError('Use 1–100 whole trials, a probability from 0 to 1 and a whole success count up to the number of trials.')
        n = int(a)
        xy = [(k, math.comb(n, k) * b**k * (1-b)**(n-k)) for k in range(n+1)]
        return f'P(X = {int(c)}) = {xy[int(c)][1]:.5g}', xy, 'Successes', 'Probability', xy[int(c)]
    if name == 'Projectile motion':
        if not 0.01 <= a <= 1000 or not 1 <= b <= 90 or c < 0:
            raise ValueError('Use 0.01–1,000 m/s, 1–90 degrees and a non-negative time.')
        vx, vy = a*math.cos(math.radians(b)), a*math.sin(math.radians(b))
        landing = 2*vy/9.81
        def point(t):
            return vx*t, max(0., vy*t-4.905*t*t)
        x, y = point(min(c, landing))
        detail = ' · landed' if c >= landing else ''
        return f'x = {x:.4g} m, height = {y:.4g} m{detail}', [point(landing*i/40) for i in range(41)], 'Distance (m)', 'Height (m)', (x,y)
    raise ValueError('Choose an available simulation.')
