"""Explicit public search/link smoke; no API key, AI, cookies or challenge bypass."""
import json,sys,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from seneca_desktop.video_core import search_url,public_search_results,metadata_url,watch_url,MAX_SEARCH_BYTES


def probe(output):
    report={'time':datetime.now(timezone.utc).isoformat(),'query':'MIT OpenCourseWare linear algebra eigenvalues','api_key':False,'ai_request':False,'status':'unavailable'}
    try:
        def get(url,limit):
            # Refuse redirects exactly as the app does.
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self,*args):return None
            request=urllib.request.Request(url,headers={'User-Agent':'Seneca/0.16 (+https://github.com/sebasnyc/project-seneca-prototype)','Accept-Language':'en-US,en;q=0.8'})
            with urllib.request.build_opener(NoRedirect).open(request,timeout=25) as response:
                raw=response.read(limit+1)
                if len(raw)>limit:raise ValueError('oversized')
                return raw
        rows=public_search_results(get(search_url(report['query']),MAX_SEARCH_BYTES))
        if not rows:raise ValueError('no supported results')
        first=rows[0];metadata=json.loads(get(metadata_url(first['video']),512000))
        if not isinstance(metadata.get('title'),str) or not metadata['title']:raise ValueError('unsupported metadata')
        report.update(status='passed',result_count=len(rows),checked_url=watch_url(first['video']),checked_title=metadata['title'][:300],checked_channel=str(metadata.get('author_name',''))[:200])
    except Exception as error:report.update(reason=type(error).__name__,fallback='Ordinary browser search and manual links; no invented URLs or access bypass')
    path=Path(output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report))

if __name__=='__main__':probe(sys.argv[1])
