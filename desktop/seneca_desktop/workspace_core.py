"""Local subject/topic plans and practice. Activity progress is never mastery."""
from copy import deepcopy
from datetime import datetime,timezone
import json
import re
import uuid

from .practice_learning import BLOOM_LEVELS

MISSIONS=('Review material','Practice questions','Explain it in my own words')


def key():return uuid.uuid4().hex

def text(value,limit=160):
    if not isinstance(value,str) or not value.strip() or len(value.strip())>limit:raise ValueError(f'Enter text between 1 and {limit} characters.')
    return value.strip()


class Workspace:
    def __init__(self,data=None):
        self.data=deepcopy(data) if isinstance(data,dict) else {}
        for field in ('subjects','tasks','documents','decks','engineering_projects'):
            if not isinstance(self.data.get(field),list):self.data[field]=[]
        if not isinstance(self.data.get('attempts'),list):self.data['attempts']=[]
        if not isinstance(self.data.get('earned'),list):self.data['earned']=[]
        if type(self.data.get('gamification')) is not bool:self.data['gamification']=True
        if type(self.data.get('review_goal')) is not int or not 1<=self.data['review_goal']<=50:self.data['review_goal']=10
        used={d['citation_id'] for d in self.data['documents'] if isinstance(d,dict) and type(d.get('citation_id')) is int and 0<d['citation_id']<1000000}
        counter=max(used,default=0)+1
        seen=set()
        for document in self.data['documents']:
            if not isinstance(document,dict):continue
            identity=document.get('citation_id')
            if type(identity) is not int or identity not in used or identity in seen:
                document['citation_id']=counter;counter+=1
            seen.add(document['citation_id'])
        self.data['next_source']=max(counter,int(self.data.get('next_source',1)) if type(self.data.get('next_source',1)) is int else 1)

    @property
    def classes(self):
        """Canonical class records, using the existing encrypted subject keys."""
        return self.data['subjects']

    def subject(self,identity):
        result=next((s for s in self.data['subjects'] if isinstance(s,dict) and s.get('id')==identity),None)
        if result is None:raise ValueError('Choose an available subject.')
        return result

    def topic(self,subject,identity):
        result=next((t for t in self.subject(subject).get('topics',[]) if t.get('id')==identity),None)
        if result is None:raise ValueError('Choose an available topic.')
        return result

    def add_subject(self,name):
        item={'id':key(),'name':text(name,80),'topics':[]};self.data['subjects'].append(item);return item

    def add_topic(self,subject,name):
        item={'id':key(),'name':text(name,120),'done':[],'confidence':0}
        self.subject(subject)['topics'].append(item);return item

    def mission(self,subject,topic,index,done):
        if type(index) is not int or not 0<=index<len(MISSIONS):raise ValueError('Unknown activity.')
        item=self.topic(subject,topic);completed=set(item.get('done',[]))
        if done:completed.add(index)
        else:completed.discard(index)
        item['done']=sorted(completed)
        award=f'{topic}:{index}'
        if done and award not in self.data['earned']:self.data['earned'].append(award)

    def progress(self,subject):
        topics=self.subject(subject)['topics'];total=len(topics)*len(MISSIONS)
        return round(100*sum(len(set(t.get('done',[]))&set(range(len(MISSIONS)))) for t in topics)/total) if total else 0

    @property
    def xp(self):return 10*len(set(self.data['earned']))

    def add_document(self,document):
        value=deepcopy(document);value['citation_id']=self.data['next_source'];self.data['next_source']+=1
        value['imported_at']=datetime.now(timezone.utc).isoformat();self.data['documents'].append(value);return value

    def add_task(self,name,due,minutes,subject=None,topic=None):
        if type(minutes) is not int or not 5<=minutes<=600:raise ValueError('Choose 5–600 minutes.')
        try:parsed=datetime.fromisoformat(due)
        except (TypeError,ValueError):raise ValueError('Choose a valid deadline.') from None
        if parsed.tzinfo is None:raise ValueError('Deadline needs a timezone.')
        if subject:self.subject(subject)
        if topic:self.topic(subject,topic)
        item={'id':key(),'name':text(name),'due':parsed.isoformat(),'minutes':minutes,'subject':subject,'topic':topic,'done':False,'remind':True,'notified':False}
        self.data['tasks'].append(item);return item

    def daily_plan(self,minutes=90):
        if type(minutes) is not int or not 5<=minutes<=600:raise ValueError('Choose 5–600 available minutes.')
        remaining=minutes;plan=[]
        tasks=sorted((t for t in self.data['tasks'] if not t.get('done') and not t.get('deadline_cancelled')),key=lambda t:datetime.fromisoformat(t['due']).timestamp())
        for task in tasks:
            left=max(0,int(task.get('minutes',0)))
            while remaining>0 and left>0:
                block=min(25,left,remaining)
                plan.append({'task':task['id'],'name':task['name'],'minutes':block,'due':task['due']})
                left-=block;remaining-=block
            if remaining<=0:break
        return plan

    def add_deck(self,name,kind,items,subject=None,topic=None,verified=False,sources=None):
        items=validate_practice(kind,items)
        if subject:self.subject(subject)
        if topic:self.topic(subject,topic)
        item={'id':key(),'name':text(name,80),'kind':kind,'items':items,'subject':subject,'topic':topic,'key_reviewed':bool(verified),'sources':deepcopy(sources) if isinstance(sources,list) else []}
        self.data['decks'].append(item);return item

    def attempt(self,deck,index,answer,now=None):
        item=next((d for d in self.data['decks'] if d['id']==deck),None)
        if item is None or type(index) is not int or not 0<=index<len(item['items']):raise ValueError('Choose a practice item.')
        question=item['items'][index]
        if item['kind']=='quiz':
            if type(answer) is not int or not 0<=answer<len(question['choices']):raise ValueError('Choose an answer.')
            match=answer==question['answer']
        else:
            if type(answer) is not bool:raise ValueError('Record Recall or Again.')
            match=answer
        from .daily_core import instant,schedule,seed_reviews
        when=instant(now);seed_reviews(self.data)
        review_key=deck+':'+str(index)
        self.data['reviews'][review_key]=schedule(self.data['reviews'].get(review_key),match,when)
        event={'id':key(),'deck':deck,'item':index,'match':match,'key_reviewed':item['key_reviewed'],
               'kind':item['kind'],'subject':item.get('subject'),'topic':item.get('topic'),'when':when.isoformat()}
        self.data['attempts'].append(event)
        award=f'practice:{deck}:{index}'
        if award not in self.data['earned']:self.data['earned'].append(award)
        return event


def validate_practice(kind,items):
    if kind not in {'quiz','flashcards'} or not isinstance(items,list) or not 1<=len(items)<=30:raise ValueError('Use 1–30 quiz questions or flashcards.')
    clean=[]
    for item in items:
        if not isinstance(item,dict):raise ValueError('Each practice item must be an object.')
        if kind=='quiz':
            question=text(item.get('question'),2000);choices=item.get('choices');answer=item.get('answer')
            if not isinstance(choices,list) or not 2<=len(choices)<=6:raise ValueError('Each quiz needs 2–6 choices.')
            choices=[text(c,1000) for c in choices]
            if type(answer) is not int or not 0<=answer<len(choices):raise ValueError('Answer must be a zero-based choice index.')
            checked = {'question': question, 'choices': choices, 'answer': answer,
                       'explanation': text(item.get('explanation', 'Review this answer against your material.'), 3000)}
            if item.get('bloom') in BLOOM_LEVELS:
                checked['bloom'] = item['bloom']
            clean.append(checked)
        else:clean.append({'front':text(item.get('front'),2000),'back':text(item.get('back'),4000)})
    return clean


def parse_practice(raw):
    value=raw.strip()
    if value.startswith('```'):value=re.sub(r'^```(?:json)?\s*|\s*```$','',value)
    try:document=json.loads(value)
    except (ValueError,TypeError):raise ValueError('The response must be a JSON object with kind and items. Review or edit it before importing.') from None
    if not isinstance(document,dict):raise ValueError('Use a JSON object.')
    kind=document.get('kind');items=validate_practice(kind,document.get('items'))
    return kind,items
