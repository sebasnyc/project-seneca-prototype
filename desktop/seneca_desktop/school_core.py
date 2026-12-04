"""Bounded local calendar import and deadline-aware study-gap planning."""
from datetime import datetime,date,time,timedelta,timezone
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
import re,hashlib,json
from .workspace_core import key,text

DAYS=('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')


def aware(value):
    d=datetime.fromisoformat(value)
    if d.tzinfo is None:raise ValueError('A meeting needs a timezone.')
    return d


def term_end(first):
    """Suggest the end of the term containing the chosen first meeting."""
    for month, day in ((5, 31), (8, 31), (12, 31)):
        end = date(first.year, month, day)
        if first < end:
            return end
    return date(first.year + 1, 5, 31)


def manual_class(name,subject,weekday,start,end,first,last):
    name=text(name,120);first=date.fromisoformat(first);last=date.fromisoformat(last)
    weekdays = weekday if isinstance(weekday, (list, tuple, set, frozenset)) else (weekday,)
    if not weekdays or any(type(day) is not int or not 0 <= day <= 6 for day in weekdays) or not 0 <= (last-first).days <= 366:
        raise ValueError('Choose meeting days and a term up to one year.')
    a=time.fromisoformat(start);b=time.fromisoformat(end)
    if a>=b:raise ValueError('Class must end after it starts on the same day.')
    meetings=[];day=first
    while day<=last:
        if day.weekday() in weekdays:meetings.append({'start':datetime.combine(day,a).astimezone().isoformat(),'end':datetime.combine(day,b).astimezone().isoformat()})
        day+=timedelta(days=1)
    if not meetings:raise ValueError('No class dates fall in this term.')
    return {'id':key(),'name':name,'subject':subject,'topic':None,'meetings':meetings}


def schedule_study_block(data, assignment, start, minutes):
    task = next((task for task in data['tasks'] if task['id'] == assignment and not task.get('done')), None)
    if task is None or task.get('deadline_cancelled'):
        raise ValueError('Choose an active assignment.')
    if not 1 <= minutes <= 120:
        raise ValueError('Choose a study block of 1 to 120 minutes.')
    end = start + timedelta(minutes=minutes)
    blocks = data.get('school_blocks', [])
    if len(blocks) >= 5000:
        raise ValueError('The timetable has reached its study block limit.')
    if meetings(data, start, end) or any(aware(b['start']) < end and aware(b['end']) > start for b in blocks):
        raise ValueError('This time overlaps another entry. Choose a different time.')
    data.setdefault('school_blocks', []).append({'id': key(), 'task': assignment, 'name': task['name'], 'subject': task.get('subject'),
                   'topic': task.get('topic'), 'start': start.isoformat(), 'end': end.isoformat(),
                   'minutes': minutes, 'done': False, 'late': end > aware(task['due']), 'deadline': task['due']})


def import_ics(raw,first=None,weeks=16):
    """Import dated meetings, not calendar accounts. Unsupported recurrence fails visibly."""
    if not isinstance(raw,str) or len(raw.encode())>512*1024:raise ValueError('Choose a calendar up to 512 KiB.')
    if type(weeks) is not int or not 1<=weeks<=52:raise ValueError('Choose 1–52 weeks.')
    first=first or datetime.now().astimezone();until=first+timedelta(weeks=weeks)
    raw=re.sub(r'\r?\n[ \t]','',raw);events=[];current=None
    for line in raw.splitlines():
        if line=='BEGIN:VEVENT':
            if current is not None:raise ValueError('Nested calendar events are unsupported.')
            current={}
        elif line=='END:VEVENT':
            if current is not None:events.append(current);current=None
        elif current is not None and ':' in line:
            head,value=line.split(':',1);parts=head.split(';');field=parts[0].upper();params={}
            for param in parts[1:]:
                if '=' in param:k,v=param.split('=',1);params[k.upper()]=v.strip('"')
            current.setdefault(field,[]).append((params,value))
    if 'BEGIN:VCALENDAR' not in raw or current is not None or len(events)>500:raise ValueError('Unsupported or oversized calendar structure.')
    def decode(v):return v.replace('\\n','\n').replace('\\N','\n').replace('\\,',',').replace('\\;',';').replace('\\\\','\\')
    def dt(params,v):
        if params.get('VALUE')=='DATE' or re.fullmatch(r'\d{8}',v):raise ValueError('All-day events are not class meetings.')
        utc=v.endswith('Z');plain=v[:-1] if utc else v
        try:d=datetime.strptime(plain,'%Y%m%dT%H%M%S' if len(plain)==15 else '%Y%m%dT%H%M')
        except ValueError:raise ValueError('Unsupported event time.') from None
        tz=params.get('TZID')
        if utc:return d.replace(tzinfo=timezone.utc)
        if tz:
            try:return d.replace(tzinfo=ZoneInfo(tz))
            except ZoneInfoNotFoundError:raise ValueError('Unsupported calendar timezone: '+tz[:80]) from None
        return d.astimezone()
    overrides={e.get('UID',[({},'')])[0][1] for e in events if 'RECURRENCE-ID' in e};rows=[];warnings=[]
    for index,event in enumerate(events):
        try:
            if event.get('STATUS',[({},'')])[0][1]=='CANCELLED':continue
            if 'RDATE' in event:raise ValueError('Additional recurrence dates need manual review; add these meetings manually.')
            if event.get('UID',[({},'')])[0][1] in overrides:raise ValueError('Series with changed individual occurrences need manual review; import individual meetings instead.')
            params,value=event['DTSTART'][0];start=dt(params,value)
            if 'DTEND' in event:end=dt(*event['DTEND'][0]);duration=end-start
            else:
                duration_text=event.get('DURATION',[({},'')])[0][1];match=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?',duration_text)
                if not match:raise ValueError('A class needs an end time or an hour/minute duration.')
                duration=timedelta(hours=int(match[1] or 0),minutes=int(match[2] or 0))
            if not timedelta(minutes=1)<=duration<=timedelta(hours=12):raise ValueError('Class duration must be 1 minute to 12 hours.')
            name=text(decode(event.get('SUMMARY',[({},'Class')])[0][1]),120);excluded=set()
            for params,values in event.get('EXDATE',[]):excluded.update(dt(params,v).astimezone(timezone.utc) for v in values.split(','))
            rule={}
            if 'RRULE' in event:
                rule=dict(part.split('=',1) for part in event['RRULE'][0][1].split(';'))
                if set(rule)-{'FREQ','INTERVAL','COUNT','UNTIL','BYDAY','WKST'} or rule.get('FREQ') not in {'WEEKLY','DAILY'}:raise ValueError('Only daily/weekly calendar recurrence is supported.')
            interval=int(rule.get('INTERVAL','1'));count=int(rule.get('COUNT','10000'))
            if not 1<=interval<=52 or not 1<=count<=10000:raise ValueError('Unsupported recurrence interval/count.')
            byday=rule.get('BYDAY','').split(',') if rule.get('BYDAY') else []
            codes=['MO','TU','WE','TH','FR','SA','SU']
            if any(d not in codes for d in byday):raise ValueError('Unsupported weekday recurrence.')
            if rule.get('WKST','MO') not in codes:raise ValueError('Unsupported recurrence week start.')
            wkst=codes.index(rule.get('WKST','MO'))
            if byday and start.weekday() not in [codes.index(d) for d in byday]:raise ValueError('Recurrence weekdays disagree with the first meeting; review manually.')
            cutoff=dt({'TZID':event['DTSTART'][0][0].get('TZID')} if event['DTSTART'][0][0].get('TZID') else {},rule['UNTIL']) if 'UNTIL' in rule else until
            meetings=[];day=start.date();seen=0
            if rule and (first.date()-day).days>7300:raise ValueError('This recurring event begins too far in the past.')
            while day<=until.astimezone(start.tzinfo).date():
                diff=(day-start.date()).days
                valid=day==start.date() if not rule else (diff%interval==0 and (not byday or day.weekday() in [codes.index(d) for d in byday]) if rule['FREQ']=='DAILY' else ((day-timedelta(days=(day.weekday()-wkst)%7)-(start.date()-timedelta(days=(start.weekday()-wkst)%7))).days//7)%interval==0 and day.weekday() in ([codes.index(d) for d in byday] or [start.weekday()]))
                if valid:
                    occurrence=datetime.combine(day,start.timetz())
                    if not event['DTSTART'][0][0].get('TZID') and not event['DTSTART'][0][1].endswith('Z'):occurrence=datetime.combine(day,start.time()).astimezone()
                    seen+=1
                    if seen>count or occurrence>cutoff:break
                    if occurrence not in excluded and occurrence+duration>first and occurrence<until:meetings.append({'start':occurrence.astimezone().isoformat(),'end':(occurrence+duration).astimezone().isoformat()})
                if not rule:break
                day+=timedelta(days=1)
            if meetings:rows.append({'id':key(),'name':name,'subject':None,'topic':None,'meetings':meetings,'import_key':hashlib.sha256(json.dumps([name,meetings],sort_keys=True).encode()).hexdigest()})
        except (ValueError,KeyError,TypeError) as error:warnings.append(f'Event {index+1}: '+(str(error) if isinstance(error,ValueError) else 'Missing/invalid event fields.'))
    if sum(len(r['meetings']) for r in rows)>3000:raise ValueError('Calendar exceeds 3,000 dated meetings. Import a shorter range.')
    return rows,warnings


def meetings(data,first,last):
    rows=[]
    for c in data.get('school_classes',[]):
        for m in c['meetings']:
            a=aware(m['start']);b=aware(m['end'])
            if a<last and b>first:rows.append({'class':c['id'],'name':c['name'],'subject':c.get('subject'),'start':a,'end':b})
    return sorted(rows,key=lambda r:r['start'])


def free_slots(data,now=None,days=7,daily_minutes=90):
    now=now or datetime.now().astimezone();settings=data.get('school_preferences',{});start=time.fromisoformat(settings.get('available_from','16:00'));end=time.fromisoformat(settings.get('available_until','21:00'));slots=[]
    if start>=end:raise ValueError('Available time must end after it starts.')
    for i in range(days):
        day=now.date()+timedelta(days=i);a=datetime.combine(day,start).astimezone();b=datetime.combine(day,end).astimezone()
        # Explicit fixed availability; never infer calendar access or screen activity.
        a=max(a,now);a=a.replace(second=0,microsecond=0)+timedelta(minutes=(-a.minute)%5 or (5 if now.second and a==now.replace(second=0,microsecond=0) else 0))
        if a>=b:continue
        gaps=[(a,b)]
        for event in meetings(data,a,b):
            left=event['start']-timedelta(minutes=10);right=event['end']+timedelta(minutes=10);next_gaps=[]
            for x,y in gaps:
                if right<=x or left>=y:next_gaps.append((x,y))
                else:
                    if x<left:next_gaps.append((x,left))
                    if right<y:next_gaps.append((right,y))
            gaps=next_gaps
        remaining=daily_minutes
        for x,y in gaps:
            n=min(remaining,int((y-x).total_seconds()//60))
            if n>=5:slots.append([x,x+timedelta(minutes=n)]);remaining-=n
    return slots


def plan_fingerprint(data):return hashlib.sha256(json.dumps([data.get(k,[]) for k in ('tasks','school_classes','school_preferences','school_blocks')],sort_keys=True).encode()).hexdigest()


def catch_up_plan(data,now=None,days=7,daily_minutes=90):
    now=now or datetime.now().astimezone();slots=free_slots(data,now,days,daily_minutes);blocks=[];unplaced=[]
    tasks=sorted((t for t in data.get('tasks',[]) if not t.get('done') and not t.get('deadline_cancelled') and t['minutes']>0),key=lambda t:aware(t['due']))
    for task in tasks:
        left=task['minutes'];due=aware(task['due']);late=due<now
        for slot in slots:
            end=slot[1] if late else min(slot[1],due)
            while left and (end-slot[0]).total_seconds()>=60:
                capacity=int((end-slot[0]).total_seconds()//60);n=min(25,left,capacity)
                if n<5 and n!=left:break
                blocks.append({'id':key(),'task':task['id'],'name':task['name'],'subject':task.get('subject'),'topic':task.get('topic'),'start':slot[0].isoformat(),'end':(slot[0]+timedelta(minutes=n)).isoformat(),'minutes':n,'done':False,'late':late,'deadline':task['due']});slot[0]+=timedelta(minutes=n+5);left-=n
        if left:unplaced.append({'task':task['id'],'name':task['name'],'minutes':left,'reason':'Not enough available time before the deadline.' if not late else 'Not enough available time in this plan.'})
    return {'fingerprint':plan_fingerprint(data),'blocks':blocks,'unplaced':unplaced,'days':days,'daily_minutes':daily_minutes}


def apply_plan(data,plan):
    if plan['fingerprint']!=plan_fingerprint(data):raise ValueError('Your assignments or timetable changed. Preview the plan again.')
    data['school_blocks']=[b for b in data.get('school_blocks',[]) if b.get('done')]+plan['blocks']


def clean_extended(raw,unique,refs,tasks,note_ids):
    from .backup_core import items,ident,string,name,date as date_value,number,boolean
    result={};classes=[]
    for c in items(raw.get('school_classes',[]),200):
        rows=[]
        for m in items(c.get('meetings',[]),400):
            a=date_value(m.get('start'));b=date_value(m.get('end'))
            if not timedelta(minutes=1)<=aware(b)-aware(a)<=timedelta(hours=12):raise ValueError('Invalid calendar meeting duration.')
            rows.append({'start':a,'end':b})
        row={'id':unique(c.get('id')),'name':name(c.get('name'),120),'meetings':rows,**refs(c)}
        if 'import_key' in c:
            if not re.fullmatch('[0-9a-f]{64}',c['import_key']):raise ValueError('Invalid calendar import identity.')
            row['import_key']=c['import_key']
        classes.append(row)
    if sum(len(c['meetings']) for c in classes)>3000:raise ValueError('Timetable exceeds 3,000 meetings.')
    result['school_classes']=classes;result['school_blocks']=[]
    for b in items(raw.get('school_blocks',[]),5000):
        task=ident(b.get('task'))
        if task not in tasks and not b.get('done'):raise ValueError('Unknown assignment in study plan.')
        row={'id':unique(b.get('id')),'task':task,'name':name(b.get('name'),160),'start':date_value(b.get('start')),'end':date_value(b.get('end')),'minutes':number(b.get('minutes'),1,120),'done':boolean(b.get('done',False)),'late':boolean(b.get('late',False)),**refs(b)}
        if aware(row['end'])-aware(row['start'])!=timedelta(minutes=row['minutes']):raise ValueError('Invalid study block duration.')
        if b.get('deadline'):row['deadline']=date_value(b['deadline'])
        if b.get('completed_at'):row['completed_at']=date_value(b['completed_at'])
        result['school_blocks'].append(row)
    result['school_captures']=[]
    for c in items(raw.get('school_captures',[]),2000):
        note=ident(c.get('note'))
        result['school_captures'].append({'id':unique(c.get('id')),'note':note,'title':name(c.get('title'),160),'when':date_value(c.get('when')),**refs(c),**{k:string(c.get(k,''),4000) for k in ('clicked','unclear','next')}})
    pref=raw.get('school_preferences',{})
    if not isinstance(pref,dict):raise ValueError('Invalid school preferences.')
    start=string(pref.get('available_from','16:00'),5);end=string(pref.get('available_until','21:00'),5)
    if not re.fullmatch(r'\d{2}:\d{2}',start) or not re.fullmatch(r'\d{2}:\d{2}',end) or time.fromisoformat(start)>=time.fromisoformat(end):raise ValueError('Invalid available study hours.')
    result['school_preferences']={'available_from':start,'available_until':end,'daily_minutes':number(pref.get('daily_minutes',90),5,480),'quiet_during_class':boolean(pref.get('quiet_during_class',True))}
    draft=raw.get('school_capture_draft',{})
    if not isinstance(draft,dict):raise ValueError('Invalid class capture draft.')
    result['school_capture_draft']={**refs(draft),**{k:string(draft.get(k,''),4000) for k in ('clicked','unclear','next')}}
    return result
