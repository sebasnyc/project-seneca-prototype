"""Isolated YouTube player and native metadata lookup. Never shares an AI key."""
import json
import time
from urllib.parse import urlencode
from PySide6.QtCore import Qt,QUrl,QByteArray,QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,QLineEdit,QListWidget,QListWidgetItem,QMessageBox,QGroupBox
from PySide6.QtNetwork import QNetworkAccessManager,QNetworkRequest,QNetworkReply
from .theme import PanelHeader, role, WORK_WINDOW
from .video_core import video_id,watch_url,embed_url,metadata_url,allowed_media_url,search_url,public_search_results,MAX_SEARCH_BYTES


class VideoWindow(QDialog):
    def __init__(self,identity,parent=None):
        super().__init__(parent,WORK_WINDOW);self.identity=video_id(identity);self.setWindowTitle('Seneca · Course video');self.resize(900,650)
        layout=QVBoxLayout(self);note=QLabel('YouTube will receive this playback request. The player uses a separate temporary browser profile and starts only after your click. Some videos cannot be embedded; use Open in browser if needed.');note.setWordWrap(True);layout.addWidget(note)
        self.play=QPushButton('Load YouTube player');self.play.clicked.connect(self.load);layout.addWidget(self.play)
        self.area=QVBoxLayout();layout.addLayout(self.area,1);self.web=None;self.profile=None
        browser=QPushButton('Open video in browser');browser.clicked.connect(lambda:QDesktopServices.openUrl(QUrl(watch_url(self.identity))));layout.addWidget(browser)
    def load(self):
        if self.web:return
        from PySide6.QtWebEngineCore import QWebEngineProfile,QWebEnginePage,QWebEngineSettings,QWebEngineUrlRequestInterceptor,QWebEngineHttpRequest
        from PySide6.QtWebEngineWidgets import QWebEngineView
        class OnlyVideo(QWebEngineUrlRequestInterceptor):
            def interceptRequest(self,info):info.block(not allowed_media_url(info.requestUrl().toString()))
        class Page(QWebEnginePage):
            def acceptNavigationRequest(page,url,kind,main):
                if main and url.toString()!=embed_url(self.identity):return False
                return allowed_media_url(url.toString())
            def createWindow(page,kind):return None
            def chooseFiles(page,*args):return []
        self.profile=QWebEngineProfile(self);self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
        self.profile.downloadRequested.connect(lambda download:download.cancel())
        self.guard=OnlyVideo(self.profile);self.profile.setUrlRequestInterceptor(self.guard)
        self.web=QWebEngineView();self.page=Page(self.profile,self.web);self.web.setPage(self.page)
        settings=self.page.settings()
        for attribute,value in [(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls,False),(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,False),(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture,True),(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled,False)]:settings.setAttribute(attribute,value)
        self.page.featurePermissionRequested.connect(lambda origin,feature:self.page.setFeaturePermission(origin,feature,QWebEnginePage.PermissionPolicy.PermissionDeniedByUser))
        self.area.addWidget(self.web)
        request=QWebEngineHttpRequest(QUrl(embed_url(self.identity)));request.setHeader(QByteArray(b'Referer'),QByteArray(b'https://github.com/sebasnyc/project-seneca-prototype'))
        self.web.load(request);self.play.setEnabled(False)
    def closeEvent(self,event):
        if self.web:self.web.setUrl(QUrl('about:blank'));self.web.stop();self.web.deleteLater();self.web=None
        event.accept()


class VideoSearch(QDialog):
    def __init__(self,owner,subject,topic,save,parent=None):
        super().__init__(parent);self.owner=owner;self.subject=subject;self.topic=topic;self.save_resource=save;self.reply=None;self.mode=None;self.last_search=None;self.setWindowTitle('Seneca · Find course videos');self.resize(710,720)
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Learn from another angle','Videos','Find a source. Check the explanation.'))
        note=QLabel('Find real videos from YouTube’s public search page for free. No API key or AI credits are needed. YouTube receives the visible query. Results can be unavailable if YouTube blocks automated requests or changes its page; browser search is always available. Review relevance and accuracy yourself.');note.setWordWrap(True);layout.addWidget(note)
        self.query=QLineEdit(subject['name']+' '+(topic['name'] if topic else '')+' explained');self.query.setAccessibleName('Exact YouTube search query');layout.addWidget(self.query)
        search=role(QPushButton('Find topic videos · free'),'primary');search.clicked.connect(lambda:self.search());layout.addWidget(search)
        external=QPushButton('Search YouTube in browser · no API key');external.clicked.connect(self.browser_search);layout.addWidget(external)
        advanced=QGroupBox('Optional YouTube Data API connection');advanced.setCheckable(True);advanced.setChecked(False);advanced_layout=QVBoxLayout(advanced)
        advanced_body=QGroupBox();advanced_body.setFlat(True);advanced_fields=QVBoxLayout(advanced_body)
        self.key=QLineEdit();self.key.setEchoMode(QLineEdit.EchoMode.Password);self.key.setPlaceholderText('Optional YouTube Data API key');self.key.setText(owner.profile.data.get('youtube_key','') if owner.profile else '');advanced_fields.addWidget(self.key)
        self.channel=QLineEdit();self.channel.setPlaceholderText('Optional channel ID (UC…) for API search');advanced_fields.addWidget(self.channel)
        api=QPushButton('Search using my API key');api.clicked.connect(lambda:self.search(use_api=True));advanced_fields.addWidget(api)
        advanced_layout.addWidget(advanced_body);advanced_body.setVisible(False);advanced.toggled.connect(advanced_body.setVisible);layout.addWidget(advanced)
        row=QHBoxLayout();self.link=QLineEdit();self.link.setPlaceholderText('Or paste a YouTube video URL');row.addWidget(self.link)
        add=QPushButton('Check link');add.clicked.connect(self.check_link);row.addWidget(add);layout.addLayout(row)
        manual=QPushButton('Add link without metadata lookup');manual.clicked.connect(self.add_link);layout.addWidget(manual)
        self.results=QListWidget();layout.addWidget(self.results,1)
        select=role(QPushButton('Save selected video to this topic'),'primary');select.clicked.connect(self.select);layout.addWidget(select)
        self.status=QLabel('No request has been sent.');self.status.setTextFormat(Qt.TextFormat.PlainText);self.status.setWordWrap(True);layout.addWidget(self.status)
        self.manager=QNetworkAccessManager(self);self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.stop)
    def browser_search(self):
        from .privacy import scrub,policy
        query,_=scrub(self.query.text(),policy(self)['terms']);self.query.setText(query)
        try:url=search_url(query)
        except ValueError as e:self.status.setText(str(e));return
        if QDesktopServices.openUrl(QUrl(url)):self.status.setText('Choose a video on YouTube, then paste its link here. No Data API key is needed.')
    def add_link(self):
        if self.reply:self.status.setText('Wait for the current lookup.');return
        try:identity=video_id(self.link.text())
        except ValueError as e:self.status.setText(str(e));return
        from PySide6.QtWidgets import QInputDialog
        title,ok=QInputDialog.getText(self,'Name this video','Your label for this link (metadata is not fetched)')
        if not ok:return
        if not title.strip() or len(title.strip())>300:self.status.setText('Use a label of 1–300 characters.');return
        self.save_resource({'video':identity,'title':title.strip(),'channel':''});self.accept()
    def request(self,url,mode):
        if self.reply:self.status.setText('Wait for the current lookup.');return
        request=QNetworkRequest(QUrl(url));request.setTransferTimeout(20000);request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setRawHeader(QByteArray(b'User-Agent'),QByteArray(b'Seneca/0.16 (+https://github.com/sebasnyc/project-seneca-prototype)'))
        request.setRawHeader(QByteArray(b'Accept-Language'),QByteArray(b'en-US,en;q=0.8'))
        self.mode=mode;self.body=bytearray();self.reply=self.manager.get(request);self.reply.readyRead.connect(self.read);self.reply.finished.connect(self.finish);self.timer.start(25000)
        self.status.setText('Searching YouTube’s public page…' if mode=='public' else 'Checking real video metadata…')
    def read(self):
        if not self.reply:return
        self.body.extend(bytes(self.reply.readAll()))
        if len(self.body)>(MAX_SEARCH_BYTES if self.mode=='public' else 512000):self.stop();self.status.setText('The response was too large. Try browser search instead.')
    def search(self,use_api=False):
        if self.reply:self.status.setText('Wait for the current lookup.');return
        if self.last_search is not None and time.monotonic()-self.last_search<5:self.status.setText('Wait a few seconds before searching again.');return
        from .privacy import scrub,policy
        query,kinds=scrub(self.query.text(),policy(self)['terms']);self.query.setText(query)
        if not query.strip() or len(query)>300:self.status.setText('Use a query of 1–300 characters.');return
        if not use_api:
            self.results.clear();self.last_search=time.monotonic();self.request(search_url(query),'public');return
        key=self.key.text().strip()
        if not key:self.status.setText('The free search button needs no key. Add a YouTube Data API key only to use this optional method.');return
        channel=self.channel.text().strip()
        import re
        if channel and not re.fullmatch(r'UC[A-Za-z0-9_-]{22}',channel):self.status.setText('Use a channel ID beginning UC, or leave it blank.');return
        params={'part':'snippet','type':'video','videoEmbeddable':'true','maxResults':8,'safeSearch':'strict','q':query,'key':key}
        if channel:params['channelId']=channel
        if self.owner.profile:self.owner.profile.put('youtube_key',key)
        self.results.clear();self.last_search=time.monotonic()
        self.request('https://www.googleapis.com/youtube/v3/search?'+urlencode(params),'search')
    def check_link(self):
        if self.reply:self.status.setText('Wait for the current lookup.');return
        try:self.checked=video_id(self.link.text());url=metadata_url(self.checked)
        except ValueError as e:self.status.setText(str(e));return
        self.request(url,'link')
    def finish(self):
        if not self.reply:return
        reply=self.reply;self.reply=None;self.timer.stop();self.body.extend(bytes(reply.readAll()));status=reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute);error=reply.error();reply.deleteLater()
        if status!=200 or error!=QNetworkReply.NetworkError.NoError or len(self.body)>(MAX_SEARCH_BYTES if self.mode=='public' else 512000):self.status.setText('YouTube could not complete this lookup. Try Search in browser, or check a pasted link. No replacement links were invented.');return
        try:
            if self.mode=='public':rows=public_search_results(bytes(self.body))
            else:
                d=json.loads(self.body);rows=[]
                if self.mode in ('link','verify'):
                    if not isinstance(d['title'],str) or not d['title'].strip():raise ValueError()
                    rows=[{'video':self.checked,'title':d['title'][:300],'channel':str(d.get('author_name',''))[:200]}]
                else:
                    for item in d.get('items',[]):rows.append({'video':video_id(item['id']['videoId']),'title':str(item['snippet']['title'])[:300],'channel':str(item['snippet'].get('channelTitle',''))[:200]})
            if self.mode=='verify':self.confirm_resource(rows[0]);return
            self.results.clear()
            for row in rows:
                item=QListWidgetItem(row['title']+' · '+row['channel']);item.setData(Qt.ItemDataRole.UserRole,row);self.results.addItem(item)
            self.status.setText(f'{len(rows)} real video result(s). Check the source and relevance. The selected link will be checked before saving.' if rows else 'No supported video results were found. Try another query or Search in browser.')
        except (ValueError,TypeError,KeyError,RecursionError):self.status.setText('YouTube returned an unsupported or blocked page. Try Search in browser, then paste the chosen link. No links were invented.')
    def select(self):
        if self.reply:self.status.setText('Wait for the current lookup.');return
        item=self.results.currentItem()
        if item is None:return
        value=item.data(Qt.ItemDataRole.UserRole);self.checked=video_id(value['video']);self.request(metadata_url(self.checked),'verify')
    def confirm_resource(self,value):
        if QMessageBox.question(self,'Save video resource?',value['title']+'\nChannel: '+value['channel']+'\nSave this as a resource you selected? A search result is not an accuracy certification.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        self.save_resource(value);self.accept()
    def stop(self):
        self.timer.stop();reply=self.reply;self.reply=None
        if reply:reply.abort();reply.deleteLater()
    def closeEvent(self,event):self.stop();event.accept()
    def reject(self):self.stop();super().reject()
    def accept(self):self.stop();super().accept()
