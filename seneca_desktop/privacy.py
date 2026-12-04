"""Local text protection and explicit local-only AI policy; no network or logging."""
from copy import deepcopy
from dataclasses import replace
import re

PATTERNS=[
 ('API key',re.compile(r'\b(?:sk-or-v1-|sk-proj-|sk-|gsk_|ghp_|github_pat_)[A-Za-z0-9_-]{8,}')),
 ('authorization',re.compile(r'(?i)\bBearer\s+[A-Za-z0-9._-]{8,}')),
 ('password',re.compile(r'(?i)\b(?:password|passwd|api[_ -]?key|secret[_ -]?key|access[_ -]?token)\s*[:=]\s*[\"\']?[^\s\"\'<>;,]{3,}')),
 ('email',re.compile(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b')),
 ('SSN',re.compile(r'\b\d{3}-\d{2}-\d{4}\b')),
 ('phone',re.compile(r'(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\w)')),
 ('local path',re.compile(r'(?i)(?:[A-Z]:\\(?:Users|Documents and Settings)\\[^\s<>\"\']+|/(?:home|Users)/[^\s<>\"\']+)')),
 ('IP address',re.compile(r'(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])')),
]


def owner_profile(obj):
    seen=set()
    for _ in range(10):
        if obj is None or id(obj) in seen:return None
        seen.add(id(obj));profile=getattr(obj,'profile',None)
        if profile is not None:return profile
        study=getattr(obj,'study',None)
        if study is not None and getattr(study,'profile',None) is not None:return study.profile
        obj=obj.parent() if callable(getattr(obj,'parent',None)) else None
    return None


def policy(obj=None):
    p=owner_profile(obj);data=p.data if p else {}
    terms=[]
    for field in ('study','connection','transcription','fish_audio'):
        value=data.get(field,{})
        if isinstance(value,dict):
            key=value.get('api_key')
            if isinstance(key,str) and len(key)>=8:terms.append(key)
            provider=value.get('provider',{})
            if isinstance(provider,dict) and isinstance(provider.get('api_key'),str) and len(provider['api_key'])>=8:terms.append(provider['api_key'])
    terms.extend(t for t in data.get('private_terms',[]) if isinstance(t,str) and 3<=len(t)<=200)
    youtube_key=data.get('youtube_key')
    if isinstance(youtube_key,str) and len(youtube_key)>=8:terms.append(youtube_key)
    return {'local_only':data.get('local_only_ai') is True,'audio_allowed':data.get('cloud_audio_allowed') is True,'terms':terms}


def scrub(text,terms=()):
    found=set();result=text
    for term in sorted(set(terms),key=len,reverse=True):
        if term and term.casefold() in result.casefold():
            result=re.sub(re.escape(term),'[PRIVATE]',result,flags=re.IGNORECASE);found.add('private term')
    for kind,pattern in PATTERNS:
        result,count=pattern.subn('[PRIVATE '+kind.upper()+']',result)
        if count:found.add(kind)
    def card(m):
        digits=re.sub(r'\D','',m[0])
        if not 13<=len(digits)<=19:return m[0]
        nums=[int(c) for c in digits];total=0
        for i,n in enumerate(reversed(nums)):total+=n if i%2==0 else (2*n-9 if 2*n>9 else 2*n)
        if total%10:return m[0]
        found.add('payment card');return '[PRIVATE PAYMENT CARD]'
    result=re.sub(r'(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)',card,result)
    return result,sorted(found)


def cloud_text(text,obj=None):
    p=policy(obj)
    if p['local_only']:raise ValueError('Local-only AI is on. Choose a local connection; no cloud request was sent.')
    return scrub(text,p['terms'])


def protect_turn(config,turn,obj=None):
    if config.kind!='cloud':return turn,[]
    p=policy(obj)
    if getattr(config,'api_key','') and len(config.api_key)>=8:p['terms'].append(config.api_key)
    if p['local_only']:raise ValueError('Local-only AI is on. Choose a local connection; no cloud request was sent.')
    kinds=set();messages=[]
    for message in turn.messages:
        text,found=scrub(message['content'],p['terms']);kinds.update(found);messages.append({**message,'content':text})
    return replace(turn,messages=tuple(messages)),sorted(kinds)


def enforce_text(config,text,obj=None):
    if config.kind!='cloud':return
    p=policy(obj)
    if p['local_only']:raise ValueError('Local-only AI is on. No cloud request was sent.')
    terms=p['terms']+([config.api_key] if getattr(config,'api_key','') and len(config.api_key)>=8 else [])
    _,found=scrub(re.sub(r'\[PRIVATE(?: [A-Z ]+)?\]','',text),terms)
    if found:raise ValueError('Private information was detected. Review a protected request before sending; nothing was sent.')


def enforce_audio(config,obj=None):
    if config.kind!='cloud':return
    p=policy(obj)
    if p['local_only'] or not p['audio_allowed']:raise ValueError('Cloud audio is off for privacy. Use local transcription, or explicitly allow reviewed cloud recordings in Privacy settings.')
