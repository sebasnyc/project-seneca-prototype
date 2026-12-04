"""Explicit native multipart transcription; redirects/TLS bypasses are refused."""
import json
from PySide6.QtCore import QObject,QTimer,QUrl,Signal
from PySide6.QtNetwork import QNetworkAccessManager,QNetworkProxy,QNetworkRequest,QNetworkReply,QHttpMultiPart,QHttpPart
from .voice_core import MAX_TRANSCRIPT

MAX_RESPONSE=256*1024

class TranscriptionTransport(QObject):
    succeeded=Signal(str,str)
    failed=Signal(str,str)
    cancelled=Signal(str)
    def __init__(self,parent=None):
        super().__init__(parent)
        self.local=QNetworkAccessManager(self);self.local.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self.cloud=QNetworkAccessManager(self);self.reply=None;self.token=None;self.buffer=bytearray();self.problem=None;self.was_cancelled=False
        self.deadline=QTimer(self);self.deadline.setSingleShot(True);self.deadline.timeout.connect(self.timeout)

    def send(self,config,clip,token):
        if self.reply is not None:raise ValueError('Wait for or cancel the transcription.')
        config=config.validated()
        from .privacy import enforce_audio
        enforce_audio(config,self)
        wav=clip.wav()
        request=QNetworkRequest(QUrl(config.endpoint));request.setRawHeader(b'Accept',b'application/json')
        request.setTransferTimeout(60000)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        if config.api_key:request.setRawHeader(b'Authorization',('Bearer '+config.api_key).encode())
        multipart=QHttpMultiPart(QHttpMultiPart.ContentType.FormDataType)
        for name,content in [('model',config.model.encode()),('response_format',b'json'),('file',wav)]:
            part=QHttpPart();disposition=f'form-data; name="{name}"'+('; filename="question.wav"' if name=='file' else '')
            part.setHeader(QNetworkRequest.KnownHeaders.ContentDispositionHeader,disposition)
            if name=='file':part.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader,'audio/wav')
            part.setBody(content);multipart.append(part)
        self.token=token;self.buffer.clear();self.problem=None;self.was_cancelled=False
        self.reply=(self.local if config.kind=='local' else self.cloud).post(request,multipart);multipart.setParent(self.reply)
        self.reply.readyRead.connect(self.read);self.reply.finished.connect(self.finished);self.deadline.start(90000)

    def read(self):
        if self.reply is None:return
        self.buffer.extend(bytes(self.reply.readAll()))
        if len(self.buffer)>MAX_RESPONSE:
            self.problem='Transcription response exceeded the size limit.';self.reply.abort()

    def timeout(self):
        if self.reply is not None:self.problem='Transcription timed out.';self.reply.abort()

    def cancel(self):
        if self.reply is not None:self.was_cancelled=True;self.reply.abort()

    def finished(self):
        reply=self.reply
        if reply is None:return
        if reply.isOpen():self.buffer.extend(bytes(reply.readAll()))
        status=reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute);error=reply.error()
        body=bytes(self.buffer);token=self.token;problem=self.problem;cancelled=self.was_cancelled
        self.reply=None;self.token=None;self.buffer.clear();self.deadline.stop();reply.deleteLater()
        if cancelled:self.cancelled.emit(token);return
        if len(body)>MAX_RESPONSE:problem='Transcription response exceeded the size limit.'
        if problem:self.failed.emit(token,problem);return
        if status is not None and 300<=int(status)<400:
            self.failed.emit(token,'Transcription redirects are not followed. Check the configured base URL.');return
        if error!=QNetworkReply.NetworkError.NoError or status is None or not 200<=int(status)<300:
            message=(f'Transcription returned HTTP {int(status)}. Check the endpoint, model and key.' if status is not None else 'Cannot reach the transcription service. Check its address, TLS certificate and availability.')
            self.failed.emit(token,message);return
        try:
            text=json.loads(body)['text']
            if not isinstance(text,str) or not text.strip() or len(text)>MAX_TRANSCRIPT:raise ValueError()
        except (ValueError,KeyError,TypeError):
            self.failed.emit(token,'The service returned an empty or unsupported transcript. Expected JSON with a text field (up to 8,000 characters).');return
        self.succeeded.emit(token,text.strip())

    def shutdown(self):self.cancel();self.deadline.stop()
