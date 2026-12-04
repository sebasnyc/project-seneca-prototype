import unittest
import json,os,subprocess,sys,textwrap
from datetime import datetime,timezone
from urllib.parse import parse_qs,urlsplit
from seneca_desktop.video_core import mark_watched,search_url,video_id,public_search_results,MAX_SEARCH_BYTES
from seneca_desktop.workspace_core import Workspace,key
from seneca_desktop.backup_core import encode,decode,merge


class VideoResourcesTests(unittest.TestCase):
    def page(self,entries):
        data={'contents':{'twoColumnSearchResultsRenderer':{'primaryContents':{'sectionListRenderer':{'contents':[{'itemSectionRenderer':{'contents':entries}}]}}}}}
        return ('<script>var ytInitialData = '+json.dumps(data)+';</script>').encode()

    def test_public_search_reads_only_real_video_metadata_not_arbitrary_urls(self):
        video={'videoRenderer':{'videoId':'dQw4w9WgXcQ','title':{'runs':[{'text':'Cell division '},{'text':'explained'}]},'ownerText':{'runs':[{'text':'Example educator'}]}}}
        raw=self.page([{'adSlotRenderer':video},video,video,{'videoRenderer':{'videoId':'invalid','title':{'simpleText':'Guess'}}},{'playlistRenderer':{'title':{'simpleText':'Playlist'}}}])
        self.assertEqual(public_search_results(raw),[{'video':'dQw4w9WgXcQ','title':'Cell division explained','channel':'Example educator'}])
        self.assertEqual(public_search_results(self.page([])),[])

    def test_blocked_malformed_and_oversized_pages_never_produce_links(self):
        for raw in (b'<html>Consent required</html>',b'<script>var ytInitialData = {broken;</script>',b'ytInitialData = {}',b'x'*(MAX_SEARCH_BYTES+1)):
            with self.assertRaises(ValueError):public_search_results(raw)

    def test_completion_is_explicit_reversible_and_preserves_original_time(self):
        resource={'video':'dQw4w9WgXcQ'}
        self.assertNotIn('watched',resource)
        when=datetime(2026,11,17,tzinfo=timezone.utc)
        mark_watched(resource,True,when)
        mark_watched(resource,True,datetime(2026,11,18,tzinfo=timezone.utc))
        self.assertEqual(resource['watched_at'],when.isoformat())
        mark_watched(resource,False)
        self.assertFalse(resource['watched']);self.assertNotIn('watched_at',resource)

    def test_completion_survives_workspace_reload_and_backup_merge(self):
        w=Workspace();s=w.add_subject('Physics');t=w.add_topic(s['id'],'Waves')
        resource={'id':key(),'video':'dQw4w9WgXcQ','title':'Wave lesson','channel':'','subject':s['id'],'topic':t['id']}
        mark_watched(resource,True);w.data['resources']=[resource]
        original={'workspace':w.data}
        restored=decode(encode(original));combined=merge(original,restored)
        records=Workspace(combined['workspace']).data['resources']
        self.assertEqual(len(records),2)
        self.assertTrue(all(v['watched'] for v in records))
        self.assertEqual(records[0]['watched_at'],records[1]['watched_at'])
        self.assertNotEqual(records[0]['id'],records[1]['id'])
        self.assertNotEqual(records[0]['subject'],records[1]['subject'])
        malformed=decode(encode(original));malformed['workspace']['resources'][0]['subject']='a'*32
        with self.assertRaises(ValueError):encode(malformed)
        malformed=decode(encode(original));malformed['workspace']['resources'][0]['watched_at']='yesterday'
        with self.assertRaises(ValueError):encode(malformed)

    def test_browser_search_encodes_query_and_links_reject_other_hosts(self):
        query='waves & energy #1'
        url=urlsplit(search_url(query))
        self.assertEqual(url.hostname,'www.youtube.com')
        self.assertEqual(parse_qs(url.query),{'search_query':[query]})
        for value in ('https://youtube.com.example.org/watch?v=dQw4w9WgXcQ','file:///etc/passwd','https://www.youtube.com/playlist?list=anything'):
            with self.assertRaises(ValueError):video_id(value)

    def test_native_free_search_verifies_selected_link_and_manual_status_saves(self):
        # Disposable Qt process: fixture HTML and replies, no internet/browser.
        script=r'''
import json
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QWidget,QMessageBox
from PySide6.QtCore import QByteArray,Qt
from PySide6.QtNetwork import QNetworkReply
from seneca_desktop.video_window import VideoSearch
from seneca_desktop.classes_page import ClassesPage
from seneca_desktop.workspace_core import Workspace,key
app=QApplication([])
model=Workspace();s=model.add_subject('Biology');t=model.add_topic(s['id'],'Mitosis')
class Owner(QWidget):
    profile=None
    def workspace(self):return model
    def save_workspace(self):self.saved+=1
    def open_workspace(self):pass
    def add_class(self):pass
    def open_today(self):pass
    def open_school(self):pass
    def open_syllabus(self):pass
owner=Owner();owner.saved=0;saved=[]
dialog=VideoSearch(owner,s,t,saved.append)
requests=[]
dialog.request=lambda url,mode:requests.append((url,mode))
dialog.search()
assert requests[-1][1]=='public' and 'Mitosis' in requests[-1][0]
assert not dialog.key.text() and not saved
def response(mode,data):
    dialog.mode=mode;dialog.body=bytearray(data)
    dialog.reply=SimpleNamespace(readAll=lambda:QByteArray(),attribute=lambda _:200,error=lambda:QNetworkReply.NetworkError.NoError,deleteLater=lambda:None)
    dialog.finish()
v={'videoRenderer':{'videoId':'dQw4w9WgXcQ','title':{'simpleText':'Mitosis lesson'},'ownerText':{'simpleText':'Educator'}}}
page={'contents':{'twoColumnSearchResultsRenderer':{'primaryContents':{'sectionListRenderer':{'contents':[{'itemSectionRenderer':{'contents':[v]}}]}}}}}
response('public',('var ytInitialData = '+json.dumps(page)+';').encode())
assert dialog.results.count()==1 and not saved
dialog.results.setCurrentRow(0);dialog.select()
assert requests[-1][1]=='verify' and requests[-1][0].startswith('https://www.youtube.com/oembed?')
with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
    response('verify',json.dumps({'title':'Checked title','author_name':'Checked educator'}).encode())
assert saved==[{'video':'dQw4w9WgXcQ','title':'Checked title','channel':'Checked educator'}]
model.data['resources']=[{'id':key(),**saved[0],'subject':s['id'],'topic':t['id']}]
course=ClassesPage(owner);course.refresh();course.videos.setCurrentRow(0)
course.set_video_watched(True)
assert model.data['resources'][0]['watched'] and owner.saved==1
assert course.videos.currentItem().text().startswith('Watched')
course.set_video_watched(False)
assert not model.data['resources'][0]['watched'] and owner.saved==2
assert 'watched_at' not in model.data['resources'][0]
course.close();dialog.close();owner.close()
'''
        result=subprocess.run([sys.executable,'-c',textwrap.dedent(script)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=25)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':unittest.main()
