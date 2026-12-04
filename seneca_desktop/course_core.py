"""Original local course conveniences; no network or fabricated assessment."""
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from .workspace_core import key,text


def edit_scope(model,subject,topic,name,notes='',level='General',approach='Worked examples'):
    record=model.topic(subject,topic) if topic else model.subject(subject)
    name=text(name,120 if topic else 80)
    if not isinstance(notes,str) or len(notes)>20000:raise ValueError('Use notes up to 20,000 characters.')
    if level not in LEVELS or approach not in APPROACHES:raise ValueError('Choose available learning preferences.')
    record.update(name=name,notes=notes,level=level,approach=approach)


LEVELS=('General','High school','Undergraduate','Graduate / research')
APPROACHES=('Worked examples','Hints first','Concise explanation','Detailed explanation','Teach-back')


def delete_scope(model,subject,topic=None):
    model.subject(subject)
    if topic:model.topic(subject,topic)
    original=deepcopy(model.data);record=model.subject(subject)
    topics={topic} if topic else {t['id'] for t in record['topics']}
    if topic:
        record['topics']=[t for t in record['topics'] if t['id']!=topic]
        if 'learning_order' in record:record['learning_order']=[identity for identity in record['learning_order'] if identity!=topic]
    else:model.data['subjects']=[s for s in model.data['subjects'] if s['id']!=subject]
    links=[]
    for field in ('tasks','documents','decks','attempts','sessions','resources','brain_notes','brain_boards','school_classes','school_blocks','school_captures','student_memory','chat_reviews','topic_reviews'):
        for item in model.data.get(field,[]):
            if (not topic and item.get('subject')==subject) or item.get('topic') in topics:
                links.append((field,item['id'],item.get('subject'),item.get('topic')))
                if not topic:item['subject']=None
                item['topic']=None
    if topic:
        for item in record.get('unscheduled',[]):
            if item.get('topic')==topic:item['topic']=None
    removed_nodes=topics|({subject} if not topic else set())
    knowledge=[e for e in model.data.get('knowledge_links',[]) if e['from_id'] in removed_nodes or e['to_id'] in removed_nodes]
    model.data['knowledge_links']=[e for e in model.data.get('knowledge_links',[]) if e not in knowledge]
    for exam in model.data.get('mock_exams',[]):
        if not topic and exam.get('subject')==subject:
            exam['subject']=None
    session=model.data.get('guided_session',{})
    if session.get('subject')==subject and (not topic or session.get('topic')==topic):
        if not topic:session['subject']=None
        session['topic']=None
    draft=model.data.get('school_capture_draft',{})
    if draft.get('subject')==subject and (not topic or draft.get('topic')==topic):
        if not topic:draft['subject']=None
        draft['topic']=None
    return {'subject':deepcopy(next(s for s in original['subjects'] if s['id']==subject)),'topic':topic,'links':links,'knowledge':knowledge}


def undo_delete(model,operation):
    subject=operation['subject'];topic=operation['topic']
    if topic:
        parent=model.subject(subject['id']);old=next(t for t in subject['topics'] if t['id']==topic)
        if any(t['id']==topic for t in parent['topics']):raise ValueError('This topic already exists.')
        parent['topics'].append(deepcopy(old))
        for pending in parent.get('unscheduled',[]):
            original=next((v for v in subject.get('unscheduled',[]) if v['name']==pending['name'] and v.get('topic')==topic),None)
            if original and pending.get('topic') is None:pending['topic']=topic
    else:
        if any(s['id']==subject['id'] for s in model.data['subjects']):raise ValueError('This subject already exists.')
        model.data['subjects'].append(deepcopy(subject))
    known={e['id'] for e in model.data.get('knowledge_links',[])}
    model.data.setdefault('knowledge_links',[]).extend(e for e in operation.get('knowledge',[]) if e['id'] not in known)
    for field,identity,sid,tid in operation['links']:
        item=next((i for i in model.data.get(field,[]) if i['id']==identity),None)
        if item and item.get('topic') is None and (item.get('subject') is None or item.get('subject')==sid):item.update(subject=sid,topic=tid)


def weekly_summary(data,now=None):
    now=now or datetime.now().astimezone();start=datetime.combine(now.date()-timedelta(days=6),datetime.min.time(),tzinfo=now.tzinfo)
    def within(value):
        try:return start<=datetime.fromisoformat(value)<=now
        except (TypeError,ValueError):return False
    attempts=[a for a in data.get('attempts',[]) if within(a.get('when'))]
    sessions=[s for s in data.get('sessions',[]) if within(s.get('when'))]
    completed=[t for t in data.get('tasks',[]) if t.get('done') and within(t.get('completed_at'))]
    reviewed=[a for a in attempts if a.get('kind')=='quiz' and a.get('key_reviewed')]
    return {'from':start.date().isoformat(),'to':now.date().isoformat(),'practice_attempts':len(attempts),'distinct_items':len({(a['deck'],a['item']) for a in attempts}),
            'reviewed_key_matches':sum(a.get('match') is True for a in reviewed),'reviewed_key_attempts':len(reviewed),
            'self_reported_recall':sum(a.get('match') is True for a in attempts if a.get('kind')=='flashcards'),
            'focus_minutes':sum(s.get('minutes',0) for s in sessions),'assignments_completed':len(completed),
            'note':'Activity and answer-key matches are separate from mastery. Older records without dates are not assigned to this week.'}


def make_revision(model,subject,answers=False):
    s=model.subject(subject);lines=['# '+s['name'],s.get('notes','')]
    for t in s['topics']:lines+=['\n## '+t['name'],t.get('notes','')]
    for d in model.data['decks']:
        if d.get('subject')!=subject:continue
        lines+=['\n## '+d['name']]
        for i,q in enumerate(d['items']):
            lines+=['\n'+str(i+1)+'. '+q.get('question',q.get('front',''))]
            if d['kind']=='quiz':
                lines.extend('- '+c for c in q['choices'])
                if answers:lines+=['Answer-key choice: '+q['choices'][q['answer']],q.get('explanation','')]
            elif answers:lines+=[q['back']]
    result='\n'.join(lines)
    if len(result.encode('utf-8'))>65536:raise ValueError('Revision pack exceeds 64 KiB. Export fewer materials.')
    return result


def study_pack(model,subject,include_sources=False):
    from .workspace_core import Workspace
    s=deepcopy(model.subject(subject));w=Workspace()
    for record in [s]+s['topics']:
        for field in ('unscheduled','notes','checkpoint','scratchpad','drawing','bookmarks','rubrics','exams'):record.pop(field,None)
        if record is not s:record.update(done=[],confidence=0)
    w.data['subjects']=[s]
    w.data['decks']=[deepcopy(d) for d in model.data['decks'] if d.get('subject')==subject]
    w.data['documents']=[deepcopy(d) for d in model.data['documents'] if d.get('subject')==subject] if include_sources else []
    if not include_sources:
        for d in w.data['decks']:d['sources']=[]
    w.data['next_source']=max((d['citation_id'] for d in w.data['documents']),default=0)+1
    return {'workspace':w.data,'chat_library':{'active':None,'records':[]},'note_draft':''}
