"""Cancellable native HTTP transport. No credentials or prompts enter the web view."""
import json
from PySide6.QtCore import QByteArray, QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkProxy, QNetworkReply, QNetworkRequest

MAX_BYTES=2*1024*1024

class TutorTransport(QObject):
    succeeded=Signal(str,str)
    failed=Signal(str,str)
    cancelled=Signal(str)

    def __init__(self,parent=None):
        super().__init__(parent)
        self.local=QNetworkAccessManager(self)
        # A local model request must not leave loopback via an inherited HTTP proxy.
        self.local.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self.cloud=QNetworkAccessManager(self)
        self.reply=None
        self.active_token=None
        self.buffer=bytearray()
        self.cancelled_by_user=False
        self.problem=None
        self.free_only=False
        self.deadline=QTimer(self);self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self._timeout)

    def send(self,config,turn):
        if self.reply is not None:
            raise ValueError('A request is already running.')
        config=config.validated()
        from .privacy import enforce_text
        for message in turn.messages:enforce_text(config,message['content'],self)
        self.free_only=config.free_only
        request=QNetworkRequest(QUrl(config.endpoint))
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader,'application/json')
        request.setRawHeader(b'Accept',b'application/json')
        request.setTransferTimeout(90000)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        if config.api_key:
            request.setRawHeader(b'Authorization',('Bearer '+config.api_key).encode('utf-8'))
        body=json.dumps(turn.payload(config),ensure_ascii=False).encode('utf-8')
        self.active_token=turn.token;self.buffer.clear();self.cancelled_by_user=False;self.problem=None
        manager=self.local if config.kind=='local' else self.cloud
        reply=manager.post(request,QByteArray(body));self.reply=reply
        reply.readyRead.connect(self._read)
        reply.finished.connect(self._finished)
        self.deadline.start(120000)

    def _read(self):
        if self.reply is None:
            return
        self.buffer.extend(bytes(self.reply.readAll()))
        if len(self.buffer)>MAX_BYTES:
            self.problem='The provider response exceeded the prototype size limit.'
            self.reply.abort()

    def _timeout(self):
        if self.reply is not None:
            self.problem='The provider timed out. Stop or retry after checking the model server.'
            self.reply.abort()

    def cancel(self):
        if self.reply is not None:
            self.cancelled_by_user=True
            self.reply.abort()

    def _finished(self):
        reply=self.reply
        if reply is None:
            return
        # Read the remaining body without calling _read(), which can abort/re-enter.
        if reply.isOpen():
            self.buffer.extend(bytes(reply.readAll()))
        token=self.active_token
        status=reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        error=reply.error()
        body=bytes(self.buffer)
        cancelled=self.cancelled_by_user
        problem=self.problem
        free_only=self.free_only
        self.free_only=False
        self.reply=None;self.active_token=None;self.buffer.clear();self.deadline.stop()
        reply.deleteLater()
        if cancelled:
            self.cancelled.emit(token);return
        if len(body)>MAX_BYTES:
            problem='The provider response exceeded the prototype size limit.'
        if problem:
            self.failed.emit(token,problem);return
        if status is not None and 300<=int(status)<400:
            self.failed.emit(token,'The provider redirected the request. Redirects are not followed; check the configured base URL.');return
        if error!=QNetworkReply.NetworkError.NoError or status is None or not 200<=int(status)<300:
            code=int(status) if status is not None else None
            if free_only and code==402:
                message='OpenRouter rejected this request because of account or key credit limits. Check your OpenRouter account and key settings. Seneca did not select a paid model.'
            elif free_only and code==429:
                message='OpenRouter free-model capacity or quota was reached. Wait before trying again, or choose another available :free model. No paid fallback was requested.'
            elif free_only and code in {404,502,503}:
                message='No available free model or provider could serve this request. Try openrouter/free later or choose a currently listed :free model. No paid fallback was requested.'
            elif code in {401,403}:
                message='The provider rejected authentication. Check the API key and access to the model.'
            elif code==429:
                message='The provider is rate-limiting requests. Wait before retrying.'
            elif code==404:
                message='The provider or model was not found (HTTP 404). Check the base URL and model name.'
            elif code is not None:
                message=f'The provider returned HTTP {code}. Check the provider and model settings.'
            elif error==QNetworkReply.NetworkError.SslHandshakeFailedError:
                message='The secure connection failed. Check the endpoint certificate and system time.'
            else:
                message='Cannot reach the configured model server. Check that it is running and that the base URL is correct.'
            self.failed.emit(token,message);return
        try:
            data=json.loads(body)
            message=data['choices'][0]['message']
            answer=message.get('content')
            if not isinstance(answer,str) or not answer.strip() or len(answer)>32000:
                raise ValueError()
        except (ValueError,KeyError,TypeError,IndexError):
            self.failed.emit(token,'The provider returned an unsupported or empty response. Use an OpenAI-compatible chat-completions endpoint.');return
        self.succeeded.emit(token,answer.strip())

    def shutdown(self):
        self.cancel();self.deadline.stop()
