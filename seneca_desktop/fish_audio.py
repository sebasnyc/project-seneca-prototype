"""Fish Audio text-to-speech: fixed HTTPS endpoint, reviewed text, no voice cloning."""
from dataclasses import dataclass,field
import json,re,uuid
from PySide6.QtCore import QObject,QTimer,QByteArray,QUrl,Signal
from PySide6.QtNetwork import QNetworkAccessManager,QNetworkReply,QNetworkRequest

ENDPOINT='https://api.fish.audio/v1/tts'
MODELS=('s2.1-pro-free','s2.1-pro','s2-pro')
MAX_AUDIO=20*1024*1024


@dataclass(frozen=True)
class FishConfig:
    api_key:str=field(default='',repr=False)
    model:str='s2.1-pro-free'
    voice:str=''
    def validated(self):
        if not isinstance(self.api_key,str) or not self.api_key.strip() or len(self.api_key)>4096 or any(c in self.api_key for c in '\r\n'):raise ValueError('Enter a valid Fish Audio API key.')
        if self.model not in MODELS:raise ValueError('Choose a supported Fish Audio model. Unknown models are blocked to avoid a provider fallback.')
        if not isinstance(self.voice,str) or (self.voice and not re.fullmatch(r'[A-Za-z0-9_-]{1,200}',self.voice)):raise ValueError('Enter a Fish Audio voice reference ID, or leave it empty for the provider default.')
        return FishConfig(self.api_key.strip(),self.model,self.voice)
    def payload(self,text):
        self.validated()
        if not isinstance(text,str) or not text.strip() or len(text)>4000:raise ValueError('Choose 1–4,000 characters for speech.')
        result={'text':text,'format':'mp3','latency':'normal'}
        if self.voice:result['reference_id']=self.voice
        return result


class FishTransport(QObject):
    ready=Signal(bytes)
    failed=Signal(str)
    generating=Signal(bool)
    def __init__(self,parent=None):
        super().__init__(parent);self.manager=QNetworkAccessManager(self);self.reply=None;self.buffer=bytearray();self.problem=None
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.timeout)
    def send(self,config,text):
        if self.reply is not None:raise ValueError('Wait for or stop the current speech request.')
        config=config.validated()
        from .privacy import enforce_text
        from types import SimpleNamespace
        enforce_text(SimpleNamespace(kind='cloud',api_key=config.api_key),text,self)
        payload=config.payload(text)
        request=QNetworkRequest(QUrl(ENDPOINT));request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader,'application/json')
        request.setRawHeader(b'Authorization',('Bearer '+config.api_key).encode());request.setRawHeader(b'model',config.model.encode())
        request.setRawHeader(b'Accept',b'audio/mpeg');request.setTransferTimeout(60000)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        self.buffer.clear();self.problem=None
        reply=self.manager.post(request,QByteArray(json.dumps(payload,ensure_ascii=False).encode('utf-8')));self.reply=reply
        reply.readyRead.connect(lambda:self.read(reply));reply.finished.connect(lambda:self.finished(reply))
        self.timer.start(120000);self.generating.emit(True)
    def read(self,reply):
        if reply is not self.reply:return
        self.buffer.extend(bytes(reply.readAll()))
        if len(self.buffer)>MAX_AUDIO:self.problem='Fish Audio response exceeded the audio limit.';reply.abort()
    def timeout(self):
        if self.reply:self.problem='Fish Audio timed out. Try again later.';self.reply.abort()
    def finished(self,reply):
        if reply is not self.reply:reply.deleteLater();return
        if reply.isOpen():self.buffer.extend(bytes(reply.readAll()))
        data=bytes(self.buffer);self.buffer.clear();self.reply=None;self.timer.stop();self.generating.emit(False)
        status=reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute);error=reply.error()
        kind=str(reply.header(QNetworkRequest.KnownHeaders.ContentTypeHeader) or '').lower();reply.deleteLater()
        if self.problem:self.failed.emit(self.problem);return
        if status in (401,403):self.failed.emit('Fish Audio rejected the key or voice access. Check your account and key.');return
        if status==429:self.failed.emit('Fish Audio usage limit reached. Try later; no alternate model was requested.');return
        if status is not None and 300<=status<400:self.failed.emit('Fish Audio redirected the request. Redirects are blocked; the key was not forwarded.');return
        if status!=200 or error!=QNetworkReply.NetworkError.NoError:self.failed.emit('Fish Audio could not generate speech. Check your model, voice access, account credits and network.');return
        if not 16<=len(data)<=MAX_AUDIO or not (kind.startswith('audio/') or kind.startswith('application/octet-stream')) or not (data.startswith(b'ID3') or (data[0]==0xff and data[1]&0xe0==0xe0)):self.failed.emit('Fish Audio returned unsupported audio. Nothing was played.');return
        self.ready.emit(data)
    def cancel(self):
        reply=self.reply;active=reply is not None;self.reply=None;self.timer.stop();self.buffer.clear();self.problem=None
        if reply:reply.abort();reply.deleteLater()
        if active:self.generating.emit(False)
