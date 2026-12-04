"""Named local conversations. Credentials stay outside individual chat records."""
from copy import deepcopy
from datetime import datetime,timezone
import re
import uuid

CHAT_FIELDS={'messages','entries','draft','mode','minutes','focus_left','source_ids','subject_id','topic_id','last_sources','source_history','brain_note_id'}


def chat_state(value):
    if not isinstance(value,dict):return {}
    return {k:deepcopy(v) for k,v in value.items() if k in CHAT_FIELDS}


def title(value):
    value=' '.join(value.split())
    if not value or len(value)>80:raise ValueError('Choose a name between 1 and 80 characters.')
    return value


class ChatLibrary:
    def __init__(self,data=None):
        data=data if isinstance(data,dict) else {}
        saved=data.get('chat_library',{})
        self.records=[]
        if isinstance(saved,dict) and isinstance(saved.get('records'),list):
            seen=set()
            for record in saved['records']:
                if not isinstance(record,dict):continue
                key=record.get('id');name=record.get('title')
                if not isinstance(key,str) or not re.fullmatch(r'[0-9a-f]{32}',key) or key in seen:continue
                if not isinstance(name,str) or not name.strip():continue
                self.records.append({'id':key,'title':name[:80],'updated':str(record.get('updated',''))[:40],'state':chat_state(record.get('state'))})
                seen.add(key)
        active=saved.get('active') if isinstance(saved,dict) else None
        self.active=active if any(r['id']==active for r in self.records) else self.records[0]['id'] if self.records else None
        if not self.records:self.create('My first conversation',chat_state(data.get('study',{})))

    @property
    def current(self):return next(r for r in self.records if r['id']==self.active)

    def create(self,name='New conversation',state=None):
        record={'id':uuid.uuid4().hex,'title':title(name),'updated':datetime.now(timezone.utc).isoformat(),'state':chat_state(state)}
        self.records.append(record);self.active=record['id'];return record

    def save(self,state):
        self.current['state']=chat_state(state)
        self.current['updated']=datetime.now(timezone.utc).isoformat()

    def select(self,key):
        if not any(r['id']==key for r in self.records):raise ValueError('That conversation is unavailable.')
        self.active=key;return deepcopy(self.current['state'])

    def rename(self,key,name):
        record=next((r for r in self.records if r['id']==key),None)
        if record is None:raise ValueError('That conversation is unavailable.')
        record['title']=title(name)

    def delete(self,key):
        if not any(r['id']==key for r in self.records):raise ValueError('That conversation is unavailable.')
        self.records=[r for r in self.records if r['id']!=key]
        if not self.records:self.create()
        elif self.active==key:self.active=self.records[-1]['id']

    def export(self):return {'active':self.active,'records':deepcopy(self.records)}
