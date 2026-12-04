"""Original local linked-note, graph and JSON Canvas domain. No network or AI."""
import json,re,math,posixpath
from functools import lru_cache
from urllib.parse import unquote
from copy import deepcopy
from datetime import datetime,timezone
from .workspace_core import key,text

LINK=re.compile(r'(?<!!)(?<!\\)\[\[([^\[\]\n]{1,640})\]\]')
ACCENTS={'Solar gold':0xcfa451,'Moon cyan':0x77d7cc,'Pearl':0xe9dfc2}


@lru_cache(maxsize=512)
def note_links(body):
    # Obsidian also supports ordinary relative Markdown links. Neither format
    # treats attachment embeds or code examples as relationships.
    from .notebook_core import CODE_RANGES
    visible = CODE_RANGES.sub('', body)
    wiki = LINK.findall(visible)
    relative = re.findall(r'(?<!!)\[[^\]\n]*\]\(<?([^<>\n)]+?\.md(?:#[^>\n)]*)?)>?\)', visible, re.I)
    return tuple(dict.fromkeys(wiki + [unquote(value) for value in relative if ':' not in value]))


def stamp():return datetime.now(timezone.utc).isoformat()


def new_note(data,title,body='',subject=None,topic=None,tags=(),source_ids=(),origin='student',*,folder=''):
    from .notebook_core import BODY_LIMIT,NOTE_LIMIT,folder_path
    title=text(title,120)
    folder=folder_path(folder)
    if len(data.get('brain_notes',[]))>=NOTE_LIMIT:raise ValueError(f'The notebook reached its {NOTE_LIMIT:,}-note limit.')
    if any(has_title(n,title) and n.get('subject')==subject and n.get('folder','')==folder for n in data.get('brain_notes',[])):
        raise ValueError('That title is already used by a note or link in this folder and course.')
    if not isinstance(body,str) or len(body)>BODY_LIMIT:raise ValueError('Use a note up to 40,000 characters.')
    now=stamp();note={'id':key(),'title':title,'body':body,'subject':subject,'topic':topic,'tags':clean_tags(tags),'source_ids':list(source_ids),'created_at':now,'updated_at':now,'origin':origin,'original':{'title':title,'body':body,'when':now},'revisions':[],'interpretations':[]}
    if folder:note['folder']=folder
    data.setdefault('brain_notes',[]).append(note);return note


def clean_tags(values):
    if not isinstance(values,(tuple,list)) or len(values)>20:raise ValueError('Use up to 20 tags.')
    return list(dict.fromkeys(text(t,40).lstrip('#') for t in values if isinstance(t,str) and t.strip()))


def old_titles(note):
    if note.get('conflict_of'):
        return note.get('aliases',[])
    return list(dict.fromkeys([note.get('original',{}).get('title',note['title'])]
                              +[r['title'] for r in note.get('revisions',[])]
                              +note.get('aliases',[])))


def has_title(note,title):
    wanted=title.strip().casefold()
    return any(value.casefold()==wanted for value in [note['title']]+old_titles(note))


def update_note(data,note,title,body,tags,*,folder=None):
    from .notebook_core import BODY_LIMIT,folder_path
    before=note.get('folder','')
    folder=before if folder is None else folder_path(folder)
    title=text(title,120)
    tags=clean_tags(tags)
    if not isinstance(body,str) or len(body)>BODY_LIMIT:
        raise ValueError('Use a note up to 40,000 characters.')
    if (title,body,tags,folder)==(note['title'],note['body'],note.get('tags',[]),before):
        return False
    if (title!=note['title'] or folder!=before) and any(n['id']!=note['id'] and has_title(n,title) and n.get('subject')==note.get('subject') and n.get('folder','')==folder
                                   for n in data.get('brain_notes',[])):
        raise ValueError('That title is already used by a note or link in this course.')
    if before and (folder != before or title.casefold() != note['title'].casefold()):
        old_path = before + '/' + note['title']
        note['link_paths'] = list(dict.fromkeys(note.get('link_paths', []) + [old_path]))[-80:]
    if title.casefold()!=note['title'].casefold():
        note['aliases']=list(dict.fromkeys(note.get('aliases',[])+[note['title']]))[-80:]
    note.setdefault('revisions',[]).append({'title':note['title'],'body':note['body'],'when':note['updated_at']})
    note['revisions']=note['revisions'][-19:]
    note.update(title=title,body=body,tags=tags,updated_at=stamp())
    if folder:note['folder']=folder
    else:note.pop('folder',None)
    return True


def link_index(notes):
    from collections import defaultdict
    from .notebook_core import note_path
    direct=defaultdict(list)
    historical=defaultdict(list)
    for note in notes:
        direct[note['title'].casefold()].append(note)
        if note.get('folder'):
            direct[note_path(note).casefold()].append(note)
        for path in note.get('link_paths', []):
            historical[path.casefold()].append(note)
        for title in old_titles(note):
            if title.casefold()!=note['title'].casefold():
                historical[title.casefold()].append(note)
                if note.get('folder'):
                    historical[(note['folder']+'/'+title).casefold()].append(note)
    return direct,historical


def resolve_link(notes,title,subject=None,*,index=None,folder=None):
    destination=title.split('|',1)[0].split('#',1)[0].strip().replace('\\','/').casefold()
    if not destination:
        return None
    wanted=destination.removesuffix('.md').removesuffix('.markdown')
    direct,historical=link_index(notes) if index is None else index
    if folder and (wanted.startswith(('./','../')) or destination.endswith(('.md','.markdown'))):
        relative=posixpath.normpath(posixpath.join(folder.casefold(),wanted))
        if relative in direct or relative in historical:wanted=relative
    wanted=wanted.lstrip('/')
    current=direct.get(wanted,[])
    old=historical.get(wanted,[])
    same_course=lambda matches:[n for n in matches if n.get('subject')==subject]
    same_folder=lambda matches:[n for n in same_course(matches) if folder is not None and n.get('folder','')==folder]
    for matches in (same_folder(current),same_folder(old),same_course(current),same_course(old),current,old):
        if matches:
            unique={n['id']:n for n in matches}
            return next(iter(unique.values())) if len(unique)==1 else None
    return None


def backlinks(data,identity,index=None):
    notes=data.get('brain_notes',[])
    index=link_index(notes) if index is None else index
    return [n for n in notes if n['id']!=identity and
            any((resolve_link(notes,t,n.get('subject'),index=index,folder=n.get('folder','')) or {}).get('id')==identity
                for t in note_links(n['body']))]


def drafts(data):
    values=data.setdefault('brain_note_drafts',{})
    legacy=data.pop('brain_editor_draft',{})
    if isinstance(legacy,dict) and legacy.get('note'):
        values.setdefault(legacy['note'],{k:legacy[k] for k in ('title','body','tags','folder') if k in legacy})
    return values


def graph_nodes(data,subject=None):
    rows=[]
    for s in data.get('subjects',[]):
        if subject and s['id']!=subject:continue
        rows.append({'id':s['id'],'label':s['name'],'kind':'course','subject':s['id'],'topic':None})
        rows.extend({'id':t['id'],'label':t['name'],'kind':'topic','subject':s['id'],'topic':t['id']} for t in s['topics'])
    for n in data.get('brain_notes',[]):
        if not subject or n.get('subject')==subject:rows.append({'id':n['id'],'label':n['title'],'kind':'note','subject':n.get('subject'),'topic':n.get('topic'),'folder':n.get('folder','')})
    for d in data.get('documents',[]):
        if not subject or d.get('subject')==subject:rows.append({'id':d['id'],'label':d['name'],'kind':'source','subject':d.get('subject'),'topic':d.get('topic')})
    return rows


def graph_edges(data,subject=None):
    ids={n['id'] for n in graph_nodes(data,subject)};edges=[deepcopy(e) for e in data.get('knowledge_links',[]) if e['from_id'] in ids and e['to_id'] in ids]
    notes=data.get('brain_notes',[])
    index=link_index(notes)
    for n in notes:
        for target in note_links(n['body']):
            resolved=resolve_link(notes,target,n.get('subject'),index=index,folder=n.get('folder',''))
            if resolved and n['id'] in ids and resolved['id'] in ids and resolved['id']!=n['id']:edges.append({'from_id':n['id'],'to_id':resolved['id'],'kind':'note link'})
        for did in n.get('source_ids',[]):
            if n['id'] in ids and did in ids:edges.append({'from_id':did,'to_id':n['id'],'kind':'source'})
    return edges


def add_relationship(data,source,target,kind):
    ids={n['id'] for n in graph_nodes(data)}
    if source not in ids or target not in ids or source==target or kind not in {'related','prerequisite'}:raise ValueError('Choose two different items and a relationship.')
    links=data.setdefault('knowledge_links',[])
    if len(links)>=3000:raise ValueError('The map reached its relationship limit.')
    if any(e['kind']==kind and ((e['from_id'],e['to_id'])==(source,target)
            or kind=='related' and (e['from_id'],e['to_id'])==(target,source)) for e in links):
        return
    if kind=='prerequisite':
        todo=[target];seen=set()
        while todo:
            node=todo.pop()
            if node==source:raise ValueError('That prerequisite would form a cycle. Use Related instead.')
            if node in seen:continue
            seen.add(node);todo.extend(e['to_id'] for e in links if e['kind']=='prerequisite' and e['from_id']==node)
    links.append({'id':key(),'from_id':source,'to_id':target,'kind':kind})


def clean_canvas(value):
    if not isinstance(value,dict) or not isinstance(value.get('nodes'),list) or not isinstance(value.get('edges',[]),list):raise ValueError('Choose a JSON Canvas document with nodes and edges.')
    if len(value['nodes'])>100 or len(value.get('edges',[]))>300:raise ValueError('Use a board with up to 100 cards and 300 connections.')
    nodes=[];ids=set();edges=[];eids=set()
    def label(v,limit):
        if not isinstance(v,str) or len(v)>limit:raise ValueError('Invalid canvas text.')
        return v
    def identity(v):
        if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',v):raise ValueError('Unsupported canvas ID.')
        return v
    def num(v,low,high):
        if type(v) not in (int,float) or not math.isfinite(v) or not low<=v<=high:raise ValueError('Canvas coordinates exceed supported bounds.')
        return float(v)
    for n in value['nodes']:
        if not isinstance(n,dict):raise ValueError('Invalid canvas card.')
        ident=identity(n.get('id'))
        if ident in ids:raise ValueError('Duplicate canvas card ID.')
        ids.add(ident);kind=n.get('type')
        if kind not in {'text','group','file','link'}:raise ValueError('Unsupported canvas card type.')
        row={'id':ident,'type':kind,'x':num(n.get('x'),-10000,10000),'y':num(n.get('y'),-10000,10000),'width':num(n.get('width'),80,1200),'height':num(n.get('height'),50,1200)}
        if kind=='text':row['text']=label(n.get('text',''),4000)
        elif kind=='group':row['label']=label(n.get('label',''),120)
        elif kind=='file':row['file']=label(n.get('file',''),1024)
        else:row['url']=label(n.get('url',''),2048)
        color=n.get('color','')
        if color and not re.fullmatch(r'(?:[1-6]|#[0-9a-fA-F]{6})',color):raise ValueError('Unsupported canvas color.')
        if color:row['color']=color
        nodes.append(row)
    for e in value.get('edges',[]):
        if not isinstance(e,dict):raise ValueError('Invalid canvas connection.')
        ident=identity(e.get('id'))
        if ident in eids:raise ValueError('Duplicate canvas connection ID.')
        eids.add(ident);source=e.get('fromNode');target=e.get('toNode')
        if source not in ids or target not in ids or source==target:raise ValueError('Canvas connection has a missing or identical card.')
        row={'id':ident,'fromNode':source,'toNode':target}
        for field in ('fromSide','toSide'):
            if field in e:
                if e[field] not in {'top','right','bottom','left'}:raise ValueError('Invalid canvas connection side.')
                row[field]=e[field]
        if 'label' in e:row['label']=label(e['label'],120)
        for field in ('fromEnd','toEnd'):
            if field in e:
                if e[field] not in {'none','arrow'}:raise ValueError('Invalid canvas arrow.')
                row[field]=e[field]
        edges.append(row)
    result={'nodes':nodes,'edges':edges}
    if len(json.dumps(result).encode())>512*1024:raise ValueError('Canvas exceeds 512 KiB.')
    return result


def timeline(data):
    rows=[]
    for n in data.get('brain_notes',[]):
        if n.get('origin')!='capture':rows.append((n['created_at'],'Imported note' if n.get('origin')=='import' else 'Your note',n['title'],n['id']))
        if n.get('updated_at')!=n['created_at']:rows.append((n['updated_at'],'Your note edited',n['title'],n['id']))
        rows.extend((a['when'],'AI interpretation attached',n['title'],n['id']) for a in n.get('interpretations',[]))
    rows.extend((c['when'],'After-class capture',c['title'],c.get('note')) for c in data.get('school_captures',[]))
    rows.extend((s['when'],'Focus completed',str(s['minutes'])+' minutes',None) for s in data.get('sessions',[]))
    rows.extend((t['completed_at'],'Assignment completed',t['name'],None) for t in data.get('tasks',[]) if t.get('done') and t.get('completed_at'))
    return sorted(rows,key=lambda r:datetime.fromisoformat(r[0]),reverse=True)[:300]


def clean_extended(raw,unique,refs,known_nodes,known_docs):
    from .backup_core import items,ident,string,name,date,excerpt
    from .notebook_core import NOTE_LIMIT,clean_assets,folder_path
    result={};notes=[]
    if 'brain_assets' in raw:result['brain_assets']=clean_assets(raw['brain_assets'])
    for n in items(raw.get('brain_notes',[]),NOTE_LIMIT):
        r={'id':unique(n.get('id')),'title':name(n.get('title'),120),'body':string(n.get('body',''),40000),**refs(n),'tags':clean_tags(n.get('tags',[])),'source_ids':[ident(v) for v in items(n.get('source_ids',[]),20)],'created_at':date(n.get('created_at')),'updated_at':date(n.get('updated_at')),'origin':n.get('origin','student'),'revisions':[],'interpretations':[]}
        if r['origin'] not in {'student','capture','import'}:raise ValueError('Invalid note origin.')
        if n.get('folder'):r['folder']=folder_path(n['folder'])
        if n.get('conflict_of'):r['conflict_of']=ident(n['conflict_of'])
        if 'link_paths' in n:r['link_paths']=[name(v,640) for v in items(n['link_paths'],80)]
        if 'capture_image' in n:
            from .capture_core import capture_image_bytes
            capture_image_bytes(n['capture_image'])
            r['capture_image'] = n['capture_image']
        if any(v not in known_docs for v in r['source_ids']):raise ValueError('Unknown note source.')
        def revision(v):return {'title':name(v.get('title'),120),'body':string(v.get('body',''),40000),'when':date(v.get('when'))}
        r['original']=revision(n.get('original',{'title':r['title'],'body':r['body'],'when':r['created_at']}))
        r['revisions']=[revision(v) for v in items(n.get('revisions',[]),19)]
        if 'aliases' in n:r['aliases']=list(dict.fromkeys(name(value,120) for value in items(n['aliases'],80)))
        for a in items(n.get('interpretations',[]),20):
            interpretation={'id':unique(a.get('id')),'body':string(a.get('body'),40000),'when':date(a.get('when')),
                            'label':string(a.get('label','Tutor response'),120)}
            if 'chat' in a:interpretation['chat']=ident(a['chat'])
            if 'sources' in a:interpretation['sources']=[excerpt(e) for e in items(a['sources'],6)]
            if 'chat' not in interpretation and 'sources' not in interpretation:raise ValueError('Invalid note interpretation.')
            r['interpretations'].append(interpretation)
        notes.append(r)
    result['brain_notes']=notes;known_nodes=known_nodes|{n['id'] for n in notes}
    result['knowledge_links']=[]
    for e in items(raw.get('knowledge_links',[]),3000):
        if e.get('from_id') not in known_nodes or e.get('to_id') not in known_nodes or e.get('from_id')==e.get('to_id') or e.get('kind') not in {'related','prerequisite'}:raise ValueError('Invalid knowledge relationship.')
        result['knowledge_links'].append({'id':unique(e.get('id')),'from_id':e['from_id'],'to_id':e['to_id'],'kind':e['kind']})
    incoming={};outgoing={}
    for edge in result['knowledge_links']:
        if edge['kind']=='prerequisite':
            incoming.setdefault(edge['from_id'],0);incoming[edge['to_id']]=incoming.get(edge['to_id'],0)+1;outgoing.setdefault(edge['from_id'],[]).append(edge['to_id'])
    ready=[node for node,degree in incoming.items() if degree==0];visited=0
    while ready:
        node=ready.pop();visited+=1
        for target in outgoing.get(node,[]):
            incoming[target]-=1
            if incoming[target]==0:ready.append(target)
    if visited!=len(incoming):raise ValueError('Prerequisite relationships contain a cycle.')
    draft=raw.get('brain_editor_draft',{})
    if not isinstance(draft,dict):raise ValueError('Invalid note draft.')
    if draft:
        if draft.get('note') not in {n['id'] for n in notes}:raise ValueError('Unknown note draft.')
        result['brain_editor_draft']={'note':ident(draft['note']),'title':string(draft.get('title',''),120),'body':string(draft.get('body',''),500000),'tags':string(draft.get('tags',''),1000)}
        if 'folder' in draft:result['brain_editor_draft']['folder']=string(draft['folder'],480)
    if 'brain_note_drafts' in raw:
        checked=raw['brain_note_drafts']
        known={n['id'] for n in notes}
        if not isinstance(checked,dict) or len(checked)>NOTE_LIMIT:raise ValueError('Invalid note drafts.')
        result['brain_note_drafts']={ident(i):{'title':string(d.get('title',''),120),'body':string(d.get('body',''),500000),
                                              'tags':string(d.get('tags',''),1000), **({'folder':string(d['folder'],480)} if 'folder' in d else {})}
                                    for i,d in checked.items() if i in known}
    result['brain_boards']=[]
    for b in items(raw.get('brain_boards',[]),100):result['brain_boards'].append({'id':unique(b.get('id')),'title':name(b.get('title'),120),**refs(b),**clean_canvas(b),'created_at':date(b.get('created_at')),'updated_at':date(b.get('updated_at'))})
    return result
