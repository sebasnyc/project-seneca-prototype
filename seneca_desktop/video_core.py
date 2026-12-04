"""Selected YouTube resources and real, explicit metadata search; no invented URLs."""
import re
import json
from datetime import datetime,timezone
from urllib.parse import urlsplit,parse_qs,urlencode


def video_id(value):
    if not isinstance(value,str):raise ValueError('Enter a YouTube video link or ID.')
    if re.fullmatch(r'[A-Za-z0-9_-]{11}',value):return value
    u=urlsplit(value.strip());host=(u.hostname or '').lower()
    if u.scheme!='https' or u.username or u.password or u.port not in (None,443):raise ValueError('Use a regular HTTPS YouTube video link.')
    identity=u.path.strip('/') if host=='youtu.be' else parse_qs(u.query).get('v',[''])[0] if host in {'youtube.com','www.youtube.com','m.youtube.com'} and u.path=='/watch' else u.path.split('/')[-1] if host in {'youtube.com','www.youtube.com','www.youtube-nocookie.com'} and u.path.startswith(('/embed/','/shorts/')) else ''
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',identity):raise ValueError('Choose an individual YouTube video, not a playlist or another website.')
    return identity


def watch_url(value):return 'https://www.youtube.com/watch?v='+video_id(value)


def search_url(query):
    if not isinstance(query,str) or not query.strip() or len(query)>300:raise ValueError('Use a topic search of 1–300 characters.')
    return 'https://www.youtube.com/results?'+urlencode({'search_query':query.strip()})


MAX_SEARCH_BYTES=4*1024*1024


def public_search_results(raw):
    """Read published search metadata without executing scripts or calling AI.

    A blocked/consent/changed page is an explicit failure, never an invitation
    to guess URLs or bypass the site's challenge.
    """
    if not isinstance(raw,bytes) or len(raw)>MAX_SEARCH_BYTES:raise ValueError('YouTube returned an oversized search page.')
    try:html=raw.decode('utf-8')
    except UnicodeError:raise ValueError('YouTube returned an unsupported search page.') from None
    assignments=re.finditer(r'(?:\bvar\s+ytInitialData|\bytInitialData|window\["ytInitialData"\])\s*=\s*(?=\{)',html)
    data=None
    for match in assignments:
        try:data,_=json.JSONDecoder().raw_decode(html,match.end());break
        except (ValueError,RecursionError):continue
    if not isinstance(data,dict):raise ValueError('YouTube search is unavailable here. Use Search in browser, then add the chosen link.')
    # Restrict discovery to the primary search results, excluding ads, sidebars
    # and arbitrary strings elsewhere in the page.
    try:sections=data['contents']['twoColumnSearchResultsRenderer']['primaryContents']['sectionListRenderer']['contents']
    except (KeyError,TypeError):raise ValueError('YouTube changed or blocked this search page. Use Search in browser instead.') from None
    if not isinstance(sections,list):raise ValueError('YouTube returned unsupported search results.')
    def label(value):
        if not isinstance(value,dict):return ''
        simple=value.get('simpleText')
        if isinstance(simple,str):return simple.strip()
        runs=value.get('runs',[])
        return ''.join(r.get('text','') for r in runs[:30] if isinstance(r,dict) and isinstance(r.get('text'),str)).strip() if isinstance(runs,list) else ''
    rows=[];seen=set()
    for section in sections[:50]:
        if not isinstance(section,dict):continue
        group=section.get('itemSectionRenderer',{})
        entries=group.get('contents',[]) if isinstance(group,dict) else []
        if not isinstance(entries,list):continue
        for entry in entries[:100]:
            v=entry.get('videoRenderer') if isinstance(entry,dict) else None
            if not isinstance(v,dict):continue
            try:identity=video_id(v.get('videoId'))
            except ValueError:continue
            title=label(v.get('title'));channel=label(v.get('ownerText')) or label(v.get('longBylineText'))
            if not title or identity in seen:continue
            seen.add(identity);rows.append({'video':identity,'title':title[:300],'channel':channel[:200]})
            if len(rows)==8:return rows
    return rows


def mark_watched(resource,watched,now=None):
    """User-reported completion only; opening a link never implies completion."""
    if type(watched) is not bool:raise ValueError('Choose a watched status.')
    video_id(resource.get('video'))
    when=now or datetime.now(timezone.utc)
    if when.tzinfo is None:raise ValueError('Completion needs a timezone.')
    resource['watched']=watched
    if watched:resource.setdefault('watched_at',when.isoformat())
    else:resource.pop('watched_at',None)

def embed_url(value):return 'https://www.youtube-nocookie.com/embed/'+video_id(value)+'?autoplay=0&rel=0'


def metadata_url(value):return 'https://www.youtube.com/oembed?'+urlencode({'url':watch_url(value),'format':'json'})


def allowed_media_url(value):
    u=urlsplit(value)
    if u.scheme!='https' or u.username or u.password or u.port not in (None,443):return False
    host=(u.hostname or '').lower()
    return host in {'www.youtube-nocookie.com','www.youtube.com','youtube.com','www.ytimg.com','i.ytimg.com','yt3.ggpht.com','youtubei.googleapis.com','jnn-pa.googleapis.com','www.gstatic.com','www.google.com','googleads.g.doubleclick.net','static.doubleclick.net'} or host.endswith('.googlevideo.com')
