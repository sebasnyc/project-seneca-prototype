"""Offline mock exams, annotated references, calendar review and encrypted revision sync."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import uuid
from zoneinfo import ZoneInfo

from .daily_core import instant
from .workspace_core import key, text, validate_practice

EMPTY_REVISION = '0'*32
SYNC_NAME = re.compile(r'Seneca-sync-([0-9a-f]{32})-([0-9a-f]{32}(?:-[0-9a-f]{32}){0,4})\.seneca-backup')
DOI = re.compile(r'10\.\d{4,9}/[^\s/?#]+(?:/[^\s?#]+)*',re.I)


def exam_seed(data, subject, minutes, count, now=None):
    if minutes not in (15,30,60) or not 1<=count<=30:
        raise ValueError('Choose 15, 30 or 60 minutes and 1–30 questions.')
    touched = {(a['deck'],a['item']) for a in data['attempts']}
    candidates = []
    for deck in data['decks']:
        if deck['kind']!='quiz' or not deck['key_reviewed'] or (subject and deck.get('subject')!=subject):
            continue
        for index in range(len(deck['items'])):
            candidates.append({'deck':deck['id'],'item':index,'topic':deck.get('topic'),'choice':None,
                               'unseen':(deck['id'],index) not in touched,'snapshot':dict(deck['items'][index])})
    if not candidates:
        raise ValueError('Add a quiz with a reviewed answer key for this course first.')
    candidates.sort(key=lambda item:(not item['unseen'],item['item'],item['deck']))
    while len(candidates)>count and len({d['topic'] for d in candidates[:count]})<2:
        other = next((i for i in range(count,len(candidates)) if candidates[i]['topic']!=candidates[0]['topic']),None)
        if other is None:
            break
        candidates[count-1] = candidates[other]
        break
    now = instant(now)
    return {'id':key(),'subject':subject,'started':now.isoformat(),'expires':(now+timedelta(minutes=minutes)).isoformat(),
            'questions':candidates[:count],'finished':None}


def grade_exam(record, model, now=None):
    if record['finished']:
        return record['finished']
    when = instant(now)
    decks = {d['id']:d for d in model.data['decks']}
    results = []
    for question in record['questions']:
        snap,choice = question['snapshot'], question['choice']
        deck = decks.get(question['deck'])
        same_key = (deck and deck['key_reviewed'] and question['item']<len(deck['items'])
                    and deck['items'][question['item']]==snap)
        if choice is not None and same_key:
            model.attempt(question['deck'],question['item'],choice,when)
        results.append(choice==snap['answer'])
    record['finished'] = {'when':when.isoformat(),'key_matches':sum(results),'items':len(results)}
    return record['finished']


def csl_references(raw):
    value = json.loads(raw)
    if not isinstance(value,list) or len(value)>500:
        raise ValueError('Choose a Zotero CSL JSON export with up to 500 records.')
    rows = []
    for r in value:
        if not isinstance(r,dict) or not isinstance(r.get('title'),str) or not r['title'].strip():
            continue
        authors = []
        names=r.get('author',[])
        for author in names[:12] if isinstance(names,list) else []:
            if isinstance(author,dict):
                parts = [author.get('given',''),author.get('family','')]
                label = author.get('literal') or ' '.join(str(p) for p in parts if p)
                authors.append(str(label)[:120])
        year = None
        try:
            candidate = r['issued']['date-parts'][0][0]
            if type(candidate) is int and 1000<=candidate<=2100:
                year = candidate
        except (TypeError,KeyError,IndexError):
            pass
        doi = str(r.get('DOI','')).strip().removeprefix('https://doi.org/')
        if not DOI.fullmatch(doi) or len(doi)>300:
            doi = ''
        rows.append({'id':key(),'title':r['title'].strip()[:300],'authors':', '.join(authors)[:1100],
                     'year':year,'doi':doi})
    if not rows:
        raise ValueError('No titled references were found.')
    return rows


def deadline_rows(raw, calendar):
    if len(raw.encode('utf-8'))>512*1024 or 'BEGIN:VCALENDAR' not in raw:
        raise ValueError('Choose an iCalendar file up to 512 KiB.')
    calendar = text(calendar,80)
    records, ignored = [], 0
    raw = re.sub(r'\r?\n[ \t]','',raw)
    blocks = list(re.finditer(r'^BEGIN:(VEVENT|VTODO)\r?\n(.*?)^END:\1\s*$',raw,re.MULTILINE|re.DOTALL))
    if len(blocks)>500:
        raise ValueError('Use a calendar with at most 500 events.')
    for block in blocks:
        fields = {}
        for line in block[2].splitlines():
            head,sep,value = line.partition(':')
            if sep:
                fields[head.split(';')[0]] = (head,value)
        try:
            uid = text(fields['UID'][1],500)
            summary = text(fields['SUMMARY'][1].replace('\\,',',').replace('\\;', ';').replace('\\n',' '),160)
            identity = hashlib.sha256((calendar+'\n'+uid).encode()).hexdigest()[:32]
            if fields.get('STATUS',('', ''))[1]=='CANCELLED':
                records.append({'external':identity,'name':summary,'due':None,'calendar':calendar})
                continue
            if fields.keys() & {'RRULE','RECURRENCE-ID','RDATE'}:
                raise ValueError('Recurring deadlines must be reviewed as individual events.')
            date_head, raw_due = fields['DUE'] if 'DUE' in fields else fields['DTSTART']
            if not re.fullmatch(r'\d{8}T\d{4}(?:\d{2})?Z?',raw_due):
                raise ValueError('An exact deadline time is required.')
            value = raw_due.rstrip('Z')
            due = datetime.strptime(value,'%Y%m%dT%H%M%S' if len(value)==15 else '%Y%m%dT%H%M')
            match = re.search(r'(?:^|;)TZID="?([^";]+)',date_head)
            if raw_due.endswith('Z'):
                due = due.replace(tzinfo=timezone.utc)
            elif match:
                due = due.replace(tzinfo=ZoneInfo(match[1]))
            else:
                raise ValueError('A deadline needs an explicit timezone.')
            records.append({'external':identity,'name':summary,'due':due.astimezone(timezone.utc).isoformat(),'calendar':calendar})
        except (KeyError,ValueError):
            ignored += 1
    if len({r['external'] for r in records})!=len(records):
        raise ValueError('The calendar contains duplicate event IDs. Review an individual export.')
    return records,ignored


def deadline_changes(data, rows):
    links = {t.get('deadline_source'):t for t in data['tasks'] if t.get('deadline_source')}
    result = []
    for row in rows:
        previous = links.get(row['external'])
        if row['due'] is None:
            if previous and not previous.get('deadline_cancelled'):
                result.append({**row,'old':previous,'change':'Cancelled'})
        elif previous is None:
            result.append({**row,'old':None,'change':'New'})
        elif (previous['name']!=row['name'] or instant(datetime.fromisoformat(previous['due']))!=datetime.fromisoformat(row['due'])
              or previous.get('deadline_cancelled')):
            result.append({**row,'old':previous,'change':'Updated'})
    return result


def apply_deadline(model,row,subject):
    old = row['old']
    if old is not None and not any(t is old for t in model.data['tasks']):
        raise ValueError('This assignment changed while the inbox was open. Import the feed again.')
    if row['due'] is None:
        if old:
            old['deadline_cancelled'] = True
            old['remind'] = False
        return
    if old:
        restored=bool(old.get('deadline_cancelled'))
        old.update(name=row['name'],due=row['due'],notified=False,deadline_cancelled=False)
        if restored:old['remind']=not old.get('done')
    else:
        item=model.add_task(row['name'],row['due'],30,subject)
        item['deadline_source']=row['external']


def sync_heads(folder):
    folder = Path(folder)
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError('Choose a local folder you can open on both computers.')
    records = {}
    for path in folder.iterdir():
        match = SYNC_NAME.fullmatch(path.name)
        if match:
            if path.is_symlink() or not path.is_file() or match[1] in records:
                raise ValueError('This sync folder has invalid revision entries.')
            records[match[1]] = (match[2].split('-'),path)
        if len(records)>250:
            raise ValueError('This sync folder has too many revisions. Archive old files to a separate folder.')
    parents = {ancestor for value in records.values() for ancestor in value[0]}
    heads = [(rev, path) for rev,(_,path) in records.items() if rev not in parents]
    if records and not heads:
        raise ValueError('This sync folder has no valid revision head.')
    return sorted(heads,key=lambda pair:pair[1].stat().st_mtime,reverse=True)


def fingerprint(profile):
    from .backup_core import clean_data
    data=clean_data(profile)
    # Looking at a conversation updates its timestamp and active pointer without editing its content.
    data['chat_library'].pop('active',None)
    for record in data['chat_library']['records']:
        record.pop('updated',None)
    raw = json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


def publish_sync(folder, profile, password, expected, reviewed=()):
    from .backup_core import encode,read_backup,write_backup
    from .backup_crypto import encrypt
    heads = sync_heads(folder)
    identities={identity for identity,_ in heads}
    if len(heads)>5:
        raise ValueError('More than five concurrent revisions. Review them and publish a combined snapshot in a new folder.')
    if not identities.issubset(set(reviewed)|{expected}) or (not heads and expected!=EMPTY_REVISION):
        raise ValueError('This folder changed on another device. Pull and review each head before publishing.')
    for _,path in heads:
        read_backup(str(path),password)
    revision = uuid.uuid4().hex
    parents='-'.join(sorted(identities)) or EMPTY_REVISION
    dest = Path(folder)/f'Seneca-sync-{revision}-{parents}.seneca-backup'
    write_backup(str(dest),encrypt(encode(profile),password))
    return revision
