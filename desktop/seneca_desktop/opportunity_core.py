"""Internship, job, research and scholarship tracking; no GUI/network side effects.

Seneca never supplies a listing. Search links send the student's own words to a
named public site in their browser, and every saved record is entered by the
student. Deadlines, eligibility and links stay exactly as the student typed them.
"""
from datetime import date, datetime, time, timezone
from urllib.parse import urlencode, urlsplit
import uuid

KINDS = ('Internship', 'Job', 'Research project', 'Scholarship')
STATUSES = ('Saved', 'Preparing', 'Submitted', 'In review', 'Accepted', 'Not selected', 'Withdrawn')
# Only these still need work before the deadline.
OPEN_STATUSES = frozenset({'Saved', 'Preparing'})
MAX_OPPORTUNITIES = 500
GUIDE_MODE = 'Opportunity guide'
REMINDER_HOUR = 9

_SUBMIT = ('Submit and keep proof',
           'Submit before the deadline, not on it. Save the confirmation email or page and set the status to Submitted.')
STEPS = {
    'Internship': (
        ('Read the whole posting', 'Note the class year, major, work authorization, location, dates and pay it asks for. Save the link and deadline here.'),
        ('Match your experience', 'List the courses, projects, jobs and clubs that show the skills in the posting.'),
        ('Tailor your resume', 'Lead with the most relevant work. Reuse the posting’s wording only where it is true for you.'),
        ('Write the cover letter or short answers', 'Say why this team, what you have done that fits, and what you want to learn.'),
        ('Line up a reference', 'Ask early, and share the posting and your resume with them.'),
        _SUBMIT,
        ('Prepare for the interview', 'Practice explaining one project start to finish. Afterward, send a short thank-you and note the next date.'),
    ),
    'Job': (
        ('Read the whole posting', 'Note the required qualifications, work authorization, location, start date and pay. Save the link and deadline here.'),
        ('Match your experience', 'List the work, projects and coursework that meet each required qualification.'),
        ('Tailor your resume', 'Lead with the most relevant experience. Reuse the posting’s wording only where it is true for you.'),
        ('Write the cover letter or short answers', 'Connect two or three things you have done to what the role needs.'),
        ('Line up references', 'Ask before you list anyone, and share the posting and your resume with them.'),
        _SUBMIT,
        ('Prepare for the interview', 'Prepare examples of your work and questions about the role. Afterward, send a short thank-you and note the next date.'),
    ),
    'Research project': (
        ('Read the program or lab description', 'Note eligibility, dates, stipend, location and who the mentors are. Save the link and deadline here.'),
        ('Learn about the research', 'Read the project page or a recent paper from the group. Write down what interests you and what you do not understand yet.'),
        ('Write your statement of interest', 'Explain what you want to work on, why this group, and the coursework or projects that prepared you.'),
        ('Gather your transcript and resume', 'Request the transcript early if the program needs an official copy.'),
        ('Request recommendation letters', 'Ask as early as you can. Share the program link, the deadline and your statement draft.'),
        _SUBMIT,
        ('Follow up', 'Note the decision date. If a mentor asks to talk, review the project again and prepare questions.'),
    ),
    'Scholarship': (
        ('Check eligibility and requirements', 'Note who can apply, the award, the deadline and every required document. Be careful with any offer that asks you to pay to apply.'),
        ('Gather your documents', 'Collect what the application lists, such as a transcript, proof of enrollment or financial information.'),
        ('Plan the essay around the prompt', 'Write down the exact prompt and word limit, then outline the experiences that answer it.'),
        ('Draft and revise the essay', 'Write in your own voice, answer every part of the prompt and ask someone to read it.'),
        ('Request recommendation letters', 'Ask as early as you can. Share the scholarship link, the deadline and your essay draft.'),
        _SUBMIT,
        ('After you apply', 'Note the decision date and thank your recommenders. Ask your financial aid office how an award affects your aid.'),
    ),
}

# Each address was opened and checked when this list was written. Sites with no
# 'query' open their own search page; nothing the student typed is sent to them.
SOURCES = (
    {'id': 'web', 'name': 'Web search (DuckDuckGo)', 'kinds': KINDS, 'url': 'https://duckduckgo.com/',
     'query': 'q', 'location': 'words', 'about': 'Searches the open web with your words.'},
    {'id': 'indeed', 'name': 'Indeed', 'kinds': ('Internship', 'Job'), 'url': 'https://www.indeed.com/jobs',
     'query': 'q', 'location': 'l', 'about': 'Internship and job listings from many employers.'},
    {'id': 'usajobs', 'name': 'USAJOBS', 'kinds': ('Internship', 'Job'), 'url': 'https://www.usajobs.gov/Search/Results',
     'query': 'k', 'location': None, 'about': 'The U.S. federal government’s official employment site. Filter by location on the page.'},
    {'id': 'nsf-reu', 'name': 'NSF REU site search', 'kinds': ('Research project',),
     'url': 'https://www.nsf.gov/funding/initiatives/reu/search', 'query': None, 'location': None,
     'about': 'Research Experiences for Undergraduates sites funded by the U.S. National Science Foundation. Search on the page.'},
    {'id': 'pathways', 'name': 'Pathways to Science', 'kinds': ('Internship', 'Research project', 'Scholarship'),
     'url': 'https://www.pathwaystoscience.org/', 'query': None, 'location': None,
     'about': 'A directory of STEM research programs, paid internships, fellowships and scholarships. Search on the page.'},
    {'id': 'careeronestop', 'name': 'CareerOneStop Scholarship Finder', 'kinds': ('Scholarship',),
     'url': 'https://www.careeronestop.org/Toolkit/Training/find-scholarships.aspx', 'query': None, 'location': None,
     'about': 'Scholarships, fellowships and grants, sponsored by the U.S. Department of Labor. Search on the page.'},
    {'id': 'student-aid', 'name': 'Federal Student Aid scholarship guide', 'kinds': ('Scholarship',),
     'url': 'https://studentaid.gov/understand-aid/types/scholarships', 'query': None, 'location': None,
     'about': 'U.S. Department of Education guidance on finding and applying for scholarships.'},
)
SEARCH_WORDS = {'Internship': 'internship', 'Job': 'jobs', 'Research project': 'undergraduate research program',
                'Scholarship': 'scholarship'}


def _text(value, limit, label, *, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit:
        raise ValueError(f'{label} must be {limit} characters or fewer.')
    value = value.strip()
    if required and not value:
        raise ValueError(f'Enter {label[0].lower()+label[1:]}.')
    return value


def _line(value, limit, label, *, required=False):
    value = _text(value, limit, label, required=required)
    if any(ord(c) < 32 for c in value):
        raise ValueError(f'{label} must be a single line.')
    return value


def clean_kind(value):
    if value not in KINDS:
        raise ValueError('Choose Internship, Job, Research project or Scholarship.')
    return value


def clean_status(value):
    if value not in STATUSES:
        raise ValueError('Choose an application status.')
    return value


def clean_link(value):
    """An empty link is allowed; a saved one is a plain HTTPS address."""
    if not isinstance(value, str):
        raise ValueError('Paste the posting’s web address.')
    value = value.strip()
    if not value:
        return ''
    if len(value) > 2000 or any(ord(c) < 33 for c in value) or '\\' in value:
        raise ValueError('Paste one web address without spaces.')
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        raise ValueError('Paste a complete web address.') from None
    if parts.scheme != 'https' or not parts.hostname or '.' not in parts.hostname:
        raise ValueError('Use the posting’s full https:// address.')
    if parts.username is not None or parts.password is not None or port not in (None, 443):
        raise ValueError('Use a regular https:// address without a sign-in or port.')
    return value


def clean_deadline(value):
    """A calendar day as YYYY-MM-DD, or None when the posting has no deadline."""
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        raise ValueError('Choose the deadline day.')
    if isinstance(value, date):
        return value.isoformat()
    try:
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError()
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError('Choose a valid deadline day.') from None


def records(data):
    if not isinstance(data.get('opportunities'), list):
        data['opportunities'] = []
    return data['opportunities']


def find(data, identity):
    result = next((r for r in records(data) if isinstance(r, dict) and r.get('id') == identity), None)
    if result is None:
        raise ValueError('Choose a saved opportunity.')
    return result


def add(data, kind, title, organization='', link='', deadline=None, notes='', now=None):
    rows = records(data)
    if len(rows) >= MAX_OPPORTUNITIES:
        raise ValueError(f'Seneca keeps up to {MAX_OPPORTUNITIES} opportunities. Delete one you no longer need.')
    when = now or datetime.now(timezone.utc)
    if when.tzinfo is None:
        raise ValueError('The saved time needs a timezone.')
    record = {'id': uuid.uuid4().hex, 'kind': clean_kind(kind), 'title': _line(title, 140, 'A title', required=True),
              'organization': _line(organization, 140, 'The organization'), 'link': clean_link(link),
              'deadline': clean_deadline(deadline), 'status': 'Saved', 'notes': _text(notes, 6000, 'Notes'),
              'steps': [], 'created': when.isoformat(), 'task': None}
    rows.append(record)
    return record


def update(data, identity, **changes):
    """Validate every change before applying any of them."""
    record = find(data, identity)
    cleaners = {'kind': clean_kind, 'title': lambda v: _line(v, 140, 'A title', required=True),
                'organization': lambda v: _line(v, 140, 'The organization'), 'link': clean_link,
                'deadline': clean_deadline, 'status': clean_status, 'notes': lambda v: _text(v, 6000, 'Notes')}
    unknown = set(changes) - set(cleaners)
    if unknown:
        raise ValueError('Unknown opportunity detail.')
    clean = {field: cleaners[field](value) for field, value in changes.items()}
    if 'kind' in clean and clean['kind'] != record['kind']:
        # Each kind has its own checklist, so earlier ticks no longer describe it.
        record['steps'] = []
    record.update(clean)
    return record


def remove(data, identity):
    record = find(data, identity)
    records(data).remove(record)
    return record


def steps(record):
    return STEPS[record['kind']]


def set_step(data, identity, index, done):
    record = find(data, identity)
    if type(index) is not int or not 0 <= index < len(steps(record)) or type(done) is not bool:
        raise ValueError('Choose a step in this checklist.')
    marked = set(record.get('steps', []))
    (marked.add if done else marked.discard)(index)
    record['steps'] = sorted(marked)
    return record


def progress(record):
    total = len(steps(record))
    return len(set(record.get('steps', [])) & set(range(total))), total


def next_step(record):
    done = set(record.get('steps', []))
    return next((step for index, step in enumerate(steps(record)) if index not in done), None)


def days_left(record, today):
    return (date.fromisoformat(record['deadline']) - today).days if record.get('deadline') else None


def deadline_text(record, today):
    left = days_left(record, today)
    if left is None:
        return 'No deadline saved'
    day = date.fromisoformat(record['deadline'])
    label = f'{day:%b} {day.day}' + (f', {day.year}' if day.year != today.year else '')
    if record.get('status') not in OPEN_STATUSES:
        return 'Deadline ' + label
    if left < 0:
        return f'Deadline passed {label}'
    return 'Due ' + ('today' if left == 0 else 'tomorrow' if left == 1 else f'in {left} days') + f' · {label}'


def summary(record, today):
    parts = [record['kind']]
    if record.get('organization'):
        parts.append(record['organization'])
    parts.append(record['status'])
    parts.append(deadline_text(record, today))
    return ' · '.join(parts)


def ordered(data, today, kind=None):
    """Applications that still need work come first, soonest deadline first."""
    rows = [r for r in records(data) if isinstance(r, dict) and r.get('kind') in KINDS and (kind is None or r['kind'] == kind)]

    def rank(record):
        waiting = record.get('status') in OPEN_STATUSES
        left = days_left(record, today)
        if waiting and left is not None and left >= 0:
            return (0, left, record['title'].casefold())
        if waiting:
            return (1, 0 if left is None else -left, record['title'].casefold())
        return (2, STATUSES.index(record['status']) if record.get('status') in STATUSES else 0, record['title'].casefold())
    return sorted(rows, key=rank)


def reminder_instant(record, zone):
    """The morning of the deadline day; the posting decides the real cut-off."""
    if not record.get('deadline'):
        raise ValueError('Save a deadline first.')
    return datetime.combine(date.fromisoformat(record['deadline']), time(REMINDER_HOUR), tzinfo=zone)


def add_deadline_task(model, identity, now):
    """Put the saved deadline in the student's assignments, once."""
    record = find(model.data, identity)
    if now.tzinfo is None:
        raise ValueError('The current time needs a timezone.')
    due = reminder_instant(record, now.tzinfo)
    if date.fromisoformat(record['deadline']) < now.date():
        raise ValueError('This deadline has passed. Update it before adding it to Calendar.')
    linked = next((t for t in model.data['tasks'] if isinstance(t, dict) and t.get('id') == record.get('task')), None)
    if linked is not None:
        if linked.get('done'):
            raise ValueError('This deadline is already in Calendar and marked done.')
        linked['due'] = due.isoformat()
        linked['name'] = 'Apply: ' + record['title']
        linked['notified'] = False
        return linked, False
    task = model.add_task('Apply: ' + record['title'], due.isoformat(), 60)
    record['task'] = task['id']
    return task, True


def search_sources(kind):
    clean_kind(kind)
    return [source for source in SOURCES if kind in source['kinds']]


def source(identity):
    result = next((s for s in SOURCES if s['id'] == identity), None)
    if result is None:
        raise ValueError('Choose a search site.')
    return result


def search_url(identity, kind, keywords='', location=''):
    """The exact address the browser will open, built only from a listed site."""
    site = source(identity)
    if clean_kind(kind) not in site['kinds']:
        raise ValueError(f'{site["name"]} does not list this kind of opportunity.')
    if site['query'] is None:
        return site['url']
    words = _line(keywords, 120, 'A field, role or interest', required=True)
    place = _line(location, 80, 'The location')
    kind_words = SEARCH_WORDS[kind]
    if site['id'] != 'web' and kind == 'Job':
        kind_words = ''
    query = ' '.join(part for part in (words, kind_words) if part)
    params = {site['query']: query}
    if place and site['location'] == 'words':
        params[site['query']] = query + ' ' + place
    elif place and site['location']:
        params[site['location']] = place
    return site['url'] + '?' + urlencode(params)


def allowed_search_url(value):
    """Only the listed sites, over HTTPS, can be opened from the Find tab."""
    try:
        parts = urlsplit(value)
        port = parts.port
    except (ValueError, AttributeError):
        return False
    if parts.scheme != 'https' or parts.username is not None or parts.password is not None or port not in (None, 443):
        return False
    return any(value == s['url'] or (s['query'] is not None and value.startswith(s['url'] + '?')) for s in SOURCES)


def guide_draft(record, today):
    """An unsent chat draft built only from what the student saved."""
    lines = [f'I’m applying for this {record["kind"].lower()} and want help with my next step.', '',
             'Title: ' + record['title']]
    if record.get('organization'):
        lines.append('Organization: ' + record['organization'])
    lines.append('Deadline: ' + (deadline_text(record, today) if record.get('deadline') else 'none saved'))
    lines.append('Status: ' + record['status'])
    step = next_step(record)
    lines.append('Next step on my checklist: ' + (step[0] if step else 'every step is ticked'))
    if record.get('notes'):
        lines += ['', 'My notes:', record['notes']]
    lines += ['', 'Requirements from the posting (paste them here; Seneca cannot open the link):', '',
              'What I have so far (resume lines, a draft answer or essay):', '']
    return '\n'.join(lines)


def search_draft(kind, keywords='', location=''):
    clean_kind(kind)
    words = _line(keywords, 120, 'A field, role or interest')
    place = _line(location, 80, 'The location')
    target = {'Internship': 'an internship', 'Job': 'a job', 'Research project': 'a research project',
              'Scholarship': 'a scholarship'}[kind]
    lines = [f'I’m looking for {target} and want help planning my search.', '']
    if words:
        lines.append('Field or interest: ' + words)
    if place:
        lines.append('Location: ' + place)
    lines += ['My year and major: ', 'What I have done so far (courses, projects, work, activities): ',
              'What I want from it: ', '',
              'Help me decide what to search for, where to look and what to prepare first.']
    return '\n'.join(lines)


def clean_extended(raw, unique, task_ids):
    """Validated copy for a portable backup; a broken record rejects the file."""
    from .backup_core import items, ident, date as instant
    result = []
    for row in items(raw.get('opportunities', []), MAX_OPPORTUNITIES):
        if not isinstance(row, dict):
            raise ValueError('Backup contains an invalid opportunity.')
        try:
            kind = clean_kind(row.get('kind'))
            marked = row.get('steps', [])
            if not isinstance(marked, list) or any(type(i) is not int or not 0 <= i < len(STEPS[kind]) for i in marked):
                raise ValueError()
            task = row.get('task')
            record = {'id': unique(row.get('id')), 'kind': kind, 'title': _line(row.get('title'), 140, 'A title', required=True),
                      'organization': _line(row.get('organization', ''), 140, 'The organization'),
                      'link': clean_link(row.get('link', '')), 'deadline': clean_deadline(row.get('deadline')),
                      'status': clean_status(row.get('status')), 'notes': _text(row.get('notes', ''), 6000, 'Notes'),
                      'steps': sorted(set(marked)), 'created': instant(row.get('created')),
                      'task': ident(task) if task is not None and ident(task) in task_ids else None}
        except ValueError:
            raise ValueError('Backup contains an invalid opportunity.') from None
        result.append(record)
    return {'opportunities': result}
