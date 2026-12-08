"""Portable study-only backups. No connection/device/startup/update settings."""
from copy import deepcopy
from datetime import datetime,timezone
import json,re,uuid,os,math
from .profile import MAX_BYTES
from .workspace_core import Workspace,validate_practice
from .tool_files import selected_path,parent_guard,regular,identity

FORMAT='seneca-study-backup'
UUID=re.compile(r'[0-9a-f]{32}')


def string(value,limit=500000):
    if not isinstance(value,str) or len(value)>limit:raise ValueError('Backup contains invalid or oversized text.')
    return value


def name(value,limit):
    value=string(value,limit)
    if not value.strip():raise ValueError('Backup contains an empty name.')
    return value


def number(value,low=0,high=1000000):
    if type(value) is not int or not low<=value<=high:raise ValueError('Backup contains an invalid number.')
    return value


def boolean(value):
    if type(value) is not bool:raise ValueError('Backup contains an invalid flag.')
    return value


def items(value,limit):
    if not isinstance(value,list) or len(value)>limit:raise ValueError('Backup contains an invalid list.')
    return value


def ident(value):
    if not isinstance(value,str) or not UUID.fullmatch(value):raise ValueError('Backup contains an invalid record ID.')
    return value


def date(value):
    try:parsed=datetime.fromisoformat(value)
    except (TypeError,ValueError):raise ValueError('Backup contains an invalid date.') from None
    if parsed.tzinfo is None:raise ValueError('Backup date needs a timezone.')
    return parsed.isoformat()


def excerpt(e):
    if not isinstance(e,dict):raise ValueError('Invalid source excerpt.')
    c=string(e.get('citation'),60)
    if not re.fullmatch(r'(?:[ST][1-9][0-9]*|D[0-9a-f]{8}) p\.[1-9][0-9]*',c):raise ValueError('Invalid source label.')
    return {'citation':c,'document':ident(e.get('document')),'name':string(e.get('name'),255),
            'page':number(e.get('page'),1),'label':string(e.get('label'),255),'text':string(e.get('text'))}


def clean_workspace(raw):
    if not isinstance(raw,dict):raise ValueError('Invalid workspace backup.')
    w=Workspace();ids=set();subjects=set();topics=set();docs=set();decks={}
    def unique(value):
        value=ident(value)
        if value in ids:raise ValueError('Backup contains duplicate IDs.')
        ids.add(value);return value
    def refs(obj):
        subject=obj.get('subject');topic=obj.get('topic')
        if subject is not None and subject not in subjects:raise ValueError('Unknown subject in backup.')
        if topic is not None and (subject,topic) not in topics:raise ValueError('Unknown topic in backup.')
        return {'subject':subject,'topic':topic}
    for s in items(raw.get('subjects',[]),200):
        sid=unique(s.get('id'));subjects.add(sid);record={'id':sid,'name':name(s.get('name'),80),'topics':[],'unscheduled':[]}
        for t in items(s.get('topics',[]),200):
            tid=unique(t.get('id'));topics.add((sid,tid))
            done=[number(n,0,2) for n in items(t.get('done',[]),3)]
            record['topics'].append({'id':tid,'name':name(t.get('name'),120),'done':sorted(set(done)),'confidence':number(t.get('confidence',0),0,5)})
        for task in items(s.get('unscheduled',[]),100):
            topic=task.get('topic')
            if topic is not None and topic not in [t['id'] for t in record['topics']]:raise ValueError('Unknown unscheduled topic.')
            record['unscheduled'].append({'name':name(task.get('name'),160),'due':None,'minutes':number(task.get('minutes'),5,600),'topic':topic})
        w.data['subjects'].append(record)
    for task in items(raw.get('tasks',[]),2000):
        r={'id':unique(task.get('id')),'name':name(task.get('name'),160),'due':date(task.get('due')),'minutes':number(task.get('minutes'),0,600),**refs(task)}
        stage=task.get('stage','To do')
        if stage not in {'To do','Working','Done'}:raise ValueError('Invalid assignment stage.')
        r['stage']='Done' if task.get('done',False) else ('Working' if stage=='Working' else 'To do')
        r.update(done=boolean(task.get('done',False)),remind=boolean(task.get('remind',True)),notified=boolean(task.get('notified',False)))
        if 'completed_at' in task:r['completed_at']=date(task['completed_at'])
        if 'exam' in task:r['exam']=ident(task['exam'])
        if 'deadline_source' in task:r['deadline_source']=ident(task['deadline_source'])
        if task.get('deadline_cancelled'):r['deadline_cancelled']=boolean(task['deadline_cancelled'])
        w.data['tasks'].append(r)
    labels=set()
    for d in items(raw.get('documents',[]),100):
        did=unique(d.get('id'));docs.add(did);citation=number(d.get('citation_id'),1)
        if citation in labels:raise ValueError('Duplicate source labels in backup.')
        labels.add(citation);sha=string(d.get('sha256'),64)
        if not re.fullmatch(r'[0-9a-f]{64}',sha):raise ValueError('Invalid document checksum.')
        pages=[]
        for p in items(d.get('pages'),50):pages.append({'number':number(p.get('number'),1),'label':string(p.get('label'),255),'text':string(p.get('text'))})
        if sum(len(p['text']) for p in pages)>500000:raise ValueError('Document text is too large.')
        w.data['documents'].append({'id':did,'name':name(d.get('name'),255),'kind':string(d.get('kind'),10),'sha256':sha,'total_pages':number(d.get('total_pages'),1),'pages':pages,'citation_id':citation,'imported_at':date(d.get('imported_at')),**refs(d)})
    for d in items(raw.get('decks',[]),1000):
        did=unique(d.get('id'));kind=d.get('kind');qs=validate_practice(kind,d.get('items'));decks[did]=len(qs)
        w.data['decks'].append({'id':did,'name':name(d.get('name'),80),'kind':kind,'items':qs,'key_reviewed':boolean(d.get('key_reviewed',False)),'sources':[excerpt(e) for e in items(d.get('sources',[]),6)],**refs(d)})
    for a in items(raw.get('attempts',[]),50000):
        deck=ident(a.get('deck'));index=number(a.get('item'),0,29)
        # Deleted decks can retain activity history, but do not enter the review queue.
        if deck in decks and index>=decks[deck]:raise ValueError('Invalid practice item index.')
        w.data['attempts'].append({'id':unique(a.get('id')),'deck':deck,'item':index,'match':boolean(a.get('match')),'key_reviewed':boolean(a.get('key_reviewed',False)),'kind':string(a.get('kind'),20),'when':date(a.get('when')),**refs(a)})
    w.data['earned']=[string(e,120) for e in items(raw.get('earned',[]),50000)]
    w.data['review_goal']=number(raw.get('review_goal',10),1,50)
    w.data['gamification']=boolean(raw.get('gamification',True))
    reviews=raw.get('reviews',{})
    if not isinstance(reviews,dict) or len(reviews)>30000:raise ValueError('Invalid review schedule.')
    w.data['reviews']={}
    for k,r in reviews.items():
        if not re.fullmatch(r'[0-9a-f]{32}:[0-9]{1,2}',k):raise ValueError('Invalid review ID.')
        w.data['reviews'][k]={'due':date(r.get('due')),'last':date(r.get('last')),'step':number(r.get('step'),0,6)}
    w.data['chat_reviews'] = [
        {'id': unique(card.get('id')), 'chat': ident(card.get('chat')),
         'question': name(card.get('question'), 8000), 'answer': name(card.get('answer'), 40000),
         'due': date(card.get('due')), 'last': date(card.get('last')), 'step': number(card.get('step'), 0, 5),
         **refs(card)}
        for card in items(raw.get('chat_reviews', []), 1000)
    ]
    w.data['topic_reviews'] = [
        {'id': unique(card.get('id')),
         'question': name(card.get('question'), 8000), 'answer': name(card.get('answer'), 40000),
         'due': date(card.get('due')), 'last': date(card.get('last')), 'step': number(card.get('step'), 0, 5),
         **refs(card)}
        for card in items(raw.get('topic_reviews', []), 1000)
    ]
    if 'tutor_preferences' in raw:
        from .tutor_guidance import preferences
        w.data['tutor_preferences'] = preferences(raw['tutor_preferences'])
    if 'night_review_size' in raw:
        w.data['night_review_size'] = number(raw['night_review_size'], 5, 30)
    if 'review_days' in raw:
        w.data['review_days'] = [date(day) for day in items(raw['review_days'], 3650)]
    if 'reviews' not in raw:
        from .daily_core import seed_reviews
        w.data.pop('reviews',None);seed_reviews(w.data)
    w.data['next_source']=max(labels,default=0)+1
    for raw_s,clean_s in zip(raw.get('subjects',[]),w.data['subjects']):
        order=[ident(i) for i in items(raw_s.get('learning_order',[]),200)]
        if len(order)!=len(set(order)) or any((clean_s['id'],i) not in topics for i in order):
            raise ValueError('Invalid course order.')
        if order:clean_s['learning_order']=order
        for original,clean in [(raw_s,clean_s)]+list(zip(raw_s.get('topics',[]),clean_s['topics'])):
            for field,limit in [('notes',20000),('checkpoint',1000),('scratchpad',20000),('level',80),('approach',80)]:
                if field in original:clean[field]=string(original[field],limit)
            if 'drawing' in original:
                from .scratch_canvas import clean_strokes
                clean['drawing']=clean_strokes(original['drawing'])
            for field in ('glossary','rubrics','exams','bookmarks'):
                if field in original:clean[field]=clean_extra(original[field],field)
    for field in ('sessions','resources'):
        if field in raw:
            w.data[field]=clean_extra(raw[field],field)
            for record in w.data[field]:unique(record['id']);record.update(refs(record))
    from .brain_core import clean_extended as clean_brain
    from .school_core import clean_extended as clean_school
    w.data.update(clean_brain(raw,unique,refs,subjects|{tid for sid,tid in topics}|docs,docs))
    w.data.update(clean_school(raw,unique,refs,{t['id'] for t in w.data['tasks']},{n['id'] for n in w.data['brain_notes']}))
    if 'opportunities' in raw:
        from .opportunity_core import clean_extended as clean_opportunities
        w.data.update(clean_opportunities(raw,unique,{t['id'] for t in w.data['tasks']}))
    w.data['student_memory']=[]
    for record in items(raw.get('student_memory',[]),200):
        kind=record.get('kind')
        if kind not in {'Goal','Explanation preference','Recurring difficulty'}:raise ValueError('Invalid student memory kind.')
        w.data['student_memory'].append({'id':unique(record.get('id')),'kind':kind,'body':name(record.get('body'),1000),
                                         'provenance':string(record.get('provenance','Entered by you'),80),**refs(record)})
    known=docs|{n['id'] for n in w.data['brain_notes']}
    w.data['connection_dismissals']=[]
    for pair in items(raw.get('connection_dismissals',[]),1000):
        if not isinstance(pair,list) or len(pair)!=2 or pair[0]==pair[1]:raise ValueError('Invalid dismissed relationship.')
        if all(ident(i) in known for i in pair):w.data['connection_dismissals'].append(pair)
    session=raw.get('guided_session',{})
    if session:
        minutes=number(session.get('minutes'),15,60)
        if minutes not in {15,30,60}:raise ValueError('Invalid guided-session duration.')
        deck=session.get('deck')
        index=number(session.get('index',0),0,29)
        w.data['guided_session']={'minutes':minutes,'left':number(session.get('left'),0,minutes*60),
                                  'deck':deck if deck in decks and index<decks[deck] else None,'index':index,
                                  'goal':string(session.get('goal',''),240),'next':string(session.get('next',''),1000),
                                  'activity':string(session.get('activity',''),4000),**refs(session)}
    if 'research_references' in raw:
        from .pilot_core import DOI
        refs_found=[]
        for source in items(raw['research_references'],500):
            doi=string(source.get('doi',''),300)
            if doi and not DOI.fullmatch(doi):raise ValueError('Invalid research DOI.')
            year=source.get('year')
            refs_found.append({'id':unique(source.get('id')),'title':name(source.get('title'),300),
                               'authors':string(source.get('authors',''),1100),'doi':doi,
                               'year':number(year,1000,2100) if year is not None else None})
        w.data['research_references']=refs_found
    if 'mock_exams' in raw:
        exam_records=[]
        for record in items(raw['mock_exams'],40):
            course=record.get('subject')
            if course is not None and course not in subjects:raise ValueError('Unknown mock exam course.')
            questions=[]
            for q in items(record.get('questions'),30):
                quiz=validate_practice('quiz',[q.get('snapshot')])[0]
                choice=q.get('choice')
                topic=q.get('topic')
                if topic is not None:topic=ident(topic)
                questions.append({'deck':ident(q.get('deck')),'item':number(q.get('item'),0,29),'topic':topic,
                                  'choice':number(choice,0,len(quiz['choices'])-1) if choice is not None else None,
                                  'unseen':boolean(q.get('unseen',False)),'snapshot':quiz})
            if not questions:raise ValueError('A mock exam needs at least one question.')
            finished=record.get('finished')
            if finished:
                finished={'when':date(finished.get('when')),
                          'key_matches':sum(q['choice']==q['snapshot']['answer'] for q in questions),'items':len(questions)}
            else:
                finished=None
            started,expires=date(record.get('started')),date(record.get('expires'))
            if not 0<(datetime.fromisoformat(expires)-datetime.fromisoformat(started)).total_seconds()<=3600:
                raise ValueError('Invalid mock exam time window.')
            exam_records.append({'id':unique(record.get('id')),'subject':course,'started':started,'expires':expires,
                                 'questions':questions,'finished':finished})
        w.data['mock_exams']=exam_records
    if 'engineering_projects' in raw:
        from .engineering_core import clean_projects
        w.data['engineering_projects']=clean_projects(raw['engineering_projects'],unique,refs,string,name,boolean,date)
    return w.data


def clean_chats(raw):
    if not isinstance(raw,dict):raise ValueError('Invalid chat backup.')
    records=[];seen=set()
    for r in items(raw.get('records',[]),500):
        key=ident(r.get('id'))
        if key in seen:raise ValueError('Duplicate conversation IDs.')
        seen.add(key);s=r.get('state',{})
        if not isinstance(s,dict):raise ValueError('Invalid conversation state.')
        messages=[]
        for index,m in enumerate(items(s.get('messages',[]),2000)):
            if m.get('role')!=('user' if index%2==0 else 'assistant'):raise ValueError('Invalid conversation order.')
            messages.append({'role':m['role'],'content':string(m.get('content'))})
        if len(messages)%2:raise ValueError('A saved conversation must contain complete turns.')
        entries=[]
        for e in items(s.get('entries',[]),4000):
            if not isinstance(e,list) or len(e)!=2:raise ValueError('Invalid transcript entry.')
            entries.append([string(e[0],100),string(e[1])])
        left=s.get('focus_left',0)
        if type(left) not in (int,float) or not math.isfinite(left) or not 0<=left<=7200:raise ValueError('Invalid paused focus time.')
        state={'messages':messages,'entries':entries,'draft':string(s.get('draft','')),'mode':s.get('mode','Explain'),'minutes':number(s.get('minutes',25),1,120),'focus_left':left,
               'brain_note_id':s.get('brain_note_id'),'source_ids':[ident(v) for v in items(s.get('source_ids',[]),100)],'subject_id':s.get('subject_id'),'topic_id':s.get('topic_id'),
               'last_sources':[excerpt(e) for e in items(s.get('last_sources',[]),6)],'source_history':{}}
        from .tutor_core import MODES
        if left>state['minutes']*60:raise ValueError('Paused focus time exceeds the saved session.')
        if state['mode'] not in MODES:raise ValueError('Invalid study mode.')
        for field in ('subject_id','topic_id','brain_note_id'):
            if state[field] is not None:ident(state[field])
        history=s.get('source_history',{})
        if not isinstance(history,dict) or len(history)>1000:raise ValueError('Invalid source history.')
        for k,v in history.items():
            if not k.isdigit() or int(k)>=len(messages) or int(k)%2!=1:raise ValueError('Invalid source history index.')
            state['source_history'][k]=[excerpt(e) for e in items(v,6)]
        records.append({'id':key,'title':name(r.get('title'),80),'updated':string(r.get('updated',''),40),'state':state})
    active=raw.get('active')
    if active is not None and active not in seen:raise ValueError('Invalid active conversation.')
    return {'active':active,'records':records}


def clean_extra(values,field):
    values=items(values,5000 if field=='sessions' else 500)
    clean=[]
    for v in values:
        if not isinstance(v,dict):raise ValueError('Invalid course record.')
        if field=='sessions':clean.append({'id':ident(v.get('id')),'when':date(v.get('when')),'minutes':number(v.get('minutes'),1,120),'subject':v.get('subject'),'topic':v.get('topic')})
        elif field=='resources':
            from .video_core import video_id
            clean.append({'id':ident(v.get('id')),'video':video_id(v.get('video')),'title':string(v.get('title'),300),'channel':string(v.get('channel',''),200),'subject':v.get('subject'),'topic':v.get('topic')})
            clean[-1]['watched']=boolean(v.get('watched',False))
            if clean[-1]['watched'] and 'watched_at' in v:clean[-1]['watched_at']=date(v['watched_at'])
        elif field=='exams':clean.append({'id':ident(v.get('id')),'name':name(v.get('name'),160),'due':date(v.get('due')),'minutes':number(v.get('minutes'),5,600)})
        elif field=='rubrics':clean.append({'id':ident(v.get('id')),'text':string(v.get('text'),500),'done':boolean(v.get('done',False))})
        elif field=='glossary':clean.append({'id':ident(v.get('id')),'term':name(v.get('term'),120),'definition':string(v.get('definition'),2000)})
        elif field=='bookmarks':clean.append({'id':ident(v.get('id')),'title':name(v.get('title'),120),'text':string(v.get('text'),20000)})
    return clean


def clean_data(raw):
    try:
        if not isinstance(raw,dict):raise ValueError('Invalid study backup.')
        return {'workspace':clean_workspace(raw.get('workspace',{})),'chat_library':clean_chats(raw.get('chat_library',{})),'note_draft':string(raw.get('note_draft',''),65536)}
    except (AttributeError,KeyError,TypeError,RecursionError):raise ValueError('The backup has an invalid structure. No data was restored.') from None


def encode(data):
    from . import __version__
    payload={'format':FORMAT,'schema':1,'app_version':__version__,'created_at':datetime.now(timezone.utc).isoformat(),'data':clean_data(data)}
    raw=json.dumps(payload,ensure_ascii=False,indent=2).encode('utf-8')
    if len(raw)>MAX_BYTES:raise ValueError('Study backup exceeds 16 MiB.')
    return raw


def decode(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_BYTES:raise ValueError('Choose a Seneca study backup up to 16 MiB.')
    try:
        payload=json.loads(raw)
        if not isinstance(payload,dict) or payload.get('format')!=FORMAT or type(payload.get('schema')) is not int or payload['schema']!=1:raise ValueError()
        return clean_data(payload.get('data'))
    except (ValueError,UnicodeError,RecursionError):raise ValueError('This is not a supported Seneca study backup. Nothing was changed.') from None


def merge(existing,imported,*,sync=False):
    from .chat_history import ChatLibrary
    result=deepcopy(existing);imported=clean_data(imported);source=imported['workspace'];target=Workspace(result.get('workspace',{}));remap={}
    def discover(v):
        if isinstance(v,dict):
            if 'id' in v:remap.setdefault(v['id'],uuid.uuid4().hex)
            for k,value in v.items():
                if k in {'document','deck','subject_id','topic_id','brain_note_id'} and isinstance(value,str) and UUID.fullmatch(value):remap.setdefault(value,uuid.uuid4().hex)
                if k=='source_ids' and isinstance(value,list):
                    for identity in value:remap.setdefault(identity,uuid.uuid4().hex)
                if isinstance(k,str) and re.fullmatch(r'[0-9a-f]{32}:[0-9]{1,2}',k):remap.setdefault(k[:32],uuid.uuid4().hex)
                discover(value)
        elif isinstance(v,list):
            for value in v:discover(value)
    from .brain_core import new_note
    note_draft={} if sync else source.get('brain_editor_draft',{})
    if note_draft:
        original=next(n for n in source['brain_notes'] if n['id']==note_draft['note'])
        body=note_draft.get('body','')
        # A long unfinished note stays a draft; do not silently trim it.
        if len(body)>40000:body='Restored long draft (see following note chunks).'
        new_note(source,'Restored note draft '+uuid.uuid4().hex[:8],body,original.get('subject'),original.get('topic'),origin='import')
        if len(note_draft.get('body',''))>40000:
            for i in range(0,len(note_draft['body']),40000):new_note(source,'Restored draft part '+uuid.uuid4().hex[:8],note_draft['body'][i:i+40000],original.get('subject'),original.get('topic'),origin='import')
    for identity,draft in ({} if sync else source.get('brain_note_drafts',{})).items():
        owner=next((row for row in source['brain_notes'] if row['id']==identity),None)
        if not owner:
            continue
        body=draft.get('body','')
        for offset in range(0,max(1,len(body)),40000):
            suffix=(' · '+str(offset//40000+1)) if len(body)>40000 else ''
            title=(draft.get('title','').strip() or owner['title'])[:85]
            new_note(source, title+' · draft '+uuid.uuid4().hex[:7]+suffix,body[offset:offset+40000],
                     owner.get('subject'),owner.get('topic'),tags=('restored draft',),origin='import')
    capture_draft=source.get('school_capture_draft',{})
    if any(capture_draft.get(k,'').strip() for k in ('clicked','unclear','next')):new_note(source,'Restored class check-in draft '+uuid.uuid4().hex[:8],'\n\n'.join(k+'\n'+capture_draft.get(k,'') for k in ('clicked','unclear','next')),capture_draft.get('subject'),capture_draft.get('topic'),origin='import')
    discover(imported)
    for d in source['documents']:
        d['citation_id']=target.data['next_source'];target.data['next_source']+=1
    # Per-reply citations describe the original request, so keep their labels,
    # messages and exact quotations. Only future workspace requests use new labels.
    def convert(value,field=None):
        if isinstance(value,dict):
            return {(remap.get(k[:32],k[:32])+k[32:] if field=='reviews' else k):convert(v,k) for k,v in value.items()}
        if isinstance(value,list):return [convert(v,field) for v in value]
        if isinstance(value,str):
            if field in {'id','document','deck','subject','topic','subject_id','topic_id','source_ids','active','exam','task','note','chat','from_id','to_id','fromNode','toNode','brain_note_id','conflict_of','learning_order','connection_dismissals'}:return remap.get(value,value)
            if field=='earned':return re.sub(r'[0-9a-f]{32}',lambda m:remap.get(m[0],m[0]),value)
            return value
        return value
    source=convert(source);chats=convert(imported['chat_library'])
    if source.get('brain_assets'):
        target.data.setdefault('brain_assets',{}).update(source['brain_assets'])
    for task in source['tasks']:
        task.pop('deadline_source',None)
    if target.data.get('mock_exams') or source.get('mock_exams'):
        # Imported copies keep their results. An unfinished imported exam is visible as a past attempt.
        for record in source.get('mock_exams',[]):
            if record['finished'] is None:
                record['finished']={'when':record['expires'],
                    'key_matches':sum(q['choice']==q['snapshot']['answer'] for q in record['questions']),
                    'items':len(record['questions'])}
        target.data['mock_exams']=(source.get('mock_exams',[])+target.data.get('mock_exams',[]))[-40:]
    if 'tutor_preferences' in source:
        from .tutor_guidance import preferences
        imported = source['tutor_preferences']
        saved = preferences(target.data.get('tutor_preferences', imported))
        saved['solution_reveals'] = max(saved['solution_reveals'], imported['solution_reveals'])
        target.data['tutor_preferences'] = saved
    if 'school_preferences' not in target.data:target.data['school_preferences']=source.get('school_preferences',{})
    for field in ('subjects','tasks','documents','decks','attempts','earned','sessions','resources','brain_notes','brain_boards','knowledge_links','school_classes','school_blocks','school_captures','student_memory','connection_dismissals','research_references','chat_reviews','topic_reviews','opportunities','engineering_projects'):
        target.data.setdefault(field,[]);target.data[field].extend(source.get(field,[]))
    if source.get('review_days'):
        target.data['review_days'] = sorted(set(target.data.get('review_days', [])+source['review_days']))
    restored_session=source.get('guided_session')
    if restored_session:
        if not target.data.get('guided_session'):
            target.data['guided_session']=restored_session
        else:
            new_note(target.data,'Restored study session · '+uuid.uuid4().hex[:8],
                     '\n\n'.join(restored_session[field] for field in ('goal','activity','next')),
                     restored_session['subject'],restored_session['topic'],tags=('checkpoint',),origin='import')
    from .daily_core import seed_reviews
    seed_reviews(target.data);target.data['reviews'].update(source['reviews']);result['workspace']=target.data
    library=ChatLibrary(result);library.records.extend(chats['records'])
    if imported.get('note_draft'):library.create('Restored note draft',{'draft':imported['note_draft']})
    # Keep the user's current conversation active after merging.
    old=ChatLibrary(result).active
    if any(r['id']==old for r in library.records):library.active=old
    result['chat_library']=library.export()
    if sync:
        return result, remap
    if len(json.dumps({'schema':2,'data':result},ensure_ascii=False).encode())>MAX_BYTES:raise ValueError('Merged data exceeds the protected profile limit. Nothing was changed.')
    return result


def read_backup(value,password=None):
    path=selected_path(value,extensions=frozenset({'.json','.seneca-backup'}))
    with parent_guard(path) as parent:
        with os.fdopen(parent.read_fd(path.name),'rb') as f:
            before=os.fstat(f.fileno());regular(before)
            from .backup_crypto import MAX_ENCRYPTED
            if before.st_size>MAX_ENCRYPTED:raise ValueError('Backup exceeds 24 MiB.')
            raw=f.read(MAX_ENCRYPTED+1)
            if identity(os.fstat(f.fileno()))!=identity(before):raise ValueError('Backup changed while reading.')
    from .backup_crypto import is_encrypted,decrypt
    if is_encrypted(raw):
        if password is None:raise ValueError('This backup requires its password.')
        raw=decrypt(raw,password)
    return decode(raw)


def write_backup(value,raw):
    from .backup_crypto import MAX_ENCRYPTED
    if len(raw)>MAX_ENCRYPTED:raise ValueError('Backup exceeds 24 MiB.')
    path=selected_path(value,extensions=frozenset({'.json','.seneca-backup'}));temp='.seneca-backup-'+uuid.uuid4().hex+'.tmp'
    with parent_guard(path) as parent:
        if parent.exists(path.name):raise ValueError('Choose a new filename. Existing backups are never overwritten.')
        try:
            with os.fdopen(parent.create_fd(temp),'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            parent.publish(temp,path.name)
        finally:
            if parent.exists(temp):parent.unlink(temp)
