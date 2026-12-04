"""Read a selected OpenStax textbook page as text without loading page scripts."""
from html.parser import HTMLParser
from html import escape
import re

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

MAX_PAGE = 2*1024*1024


def page_url(value):
    url = QUrl(value.strip(),QUrl.ParsingMode.StrictMode)
    if (not url.isValid() or url.scheme()!='https' or url.host()!='openstax.org' or url.port(-1) not in (-1,443)
            or url.userInfo() or not re.fullmatch(r'/books/[a-z0-9-]+/pages/[a-z0-9-]+/?',url.path())):
        raise ValueError('Choose a public HTTPS OpenStax book page.')
    return QUrl('https://openstax.org'+url.path())


class Exercises(HTMLParser):
    VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
    SKIP = {'script','style','svg','noscript','mjx-assistive-mml'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.current = []
        self.result = []
        self.exercise = 0
        self.problem = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            if tag=='br' and self.problem:
                self.current.append(' ')
            return
        self.stack.append(tag)
        data_type = dict(attrs).get('data-type')
        if data_type=='exercise' and not self.exercise:
            self.exercise = len(self.stack)
        if self.exercise and data_type=='problem' and not self.problem:
            self.problem = len(self.stack)
            self.current = []

    def handle_startendtag(self, tag, attrs):
        if tag not in self.VOID:
            self.handle_starttag(tag,attrs)
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return
        position = len(self.stack)-self.stack[::-1].index(tag)
        if self.problem>=position:
            value = ''.join(self.current)
            value = ' '.join(value.split())
            if 20<=len(value)<=1400 and value not in self.result:
                self.result.append(value)
            self.problem = 0
        if self.exercise>=position:
            self.exercise = 0
        del self.stack[position-1:]

    def handle_data(self,data):
        if self.problem and not any(tag in self.SKIP for tag in self.stack[self.problem:]) and len(self.current)<300:
            self.current.append(data[:1500])


def render_math(match):
    from defusedxml.ElementTree import fromstring
    from xml.etree.ElementTree import ParseError
    from defusedxml.common import DefusedXmlException

    def render(node):
        tag = node.tag.rsplit('}',1)[-1]
        if tag in {'annotation','annotation-xml'}:
            return ''
        children = [render(child) for child in node]
        if len(children)==2:
            a,b = children
            if tag=='mfrac':return f'({a})/({b})'
            if tag=='msup':return f'{a}^({b})'
            if tag=='msub':return f'{a}_({b})'
        if tag=='msqrt':return '√('+''.join(children)+')'
        return (node.text or '').strip()+''.join(children)
    try:
        return ' '+escape(render(fromstring(match[0])))+' '
    except (ParseError,DefusedXmlException,RecursionError):
        return ' [formula: see source page] '


def extract(raw, topic):
    if len(raw)>MAX_PAGE:
        raise ValueError('The page exceeded the text import limit.')
    parser = Exercises()
    html = raw.decode('utf-8',errors='replace')
    html = re.sub(r'<math\b[^>]*>.*?</math>',render_math,html,flags=re.DOTALL)
    parser.feed(html)
    if not parser.result:
        raise ValueError('No structured exercises were found. Paste a relevant selection from your browser.')
    from .learning_core import terms
    words = set(terms(topic))
    examples = sorted(parser.result, key=lambda v: -len(words.intersection(terms(v))))[:8]
    lines = []
    total = 0
    for example in examples:
        if total+len(example)>5400:
            break
        lines.append(example)
        total+=len(example)+4
    return '\n\n'.join(f'{i+1}. {example}' for i,example in enumerate(lines))


class OpenPractice(QObject):
    done = Signal(str,str)
    failed = Signal(str)

    def __init__(self,parent):
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)
        self.reply = None

    def start(self,url,topic):
        if self.reply:
            return
        url = page_url(url)
        request = QNetworkRequest(url)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setTransferTimeout(10000)
        request.setRawHeader(b'User-Agent',b'Seneca desktop practice source importer')
        reply = self.network.get(request)
        self.reply = reply
        reply.setReadBufferSize(128*1024)
        raw = bytearray()
        def read():
            raw.extend(bytes(reply.readAll()))
            if len(raw)>MAX_PAGE:
                reply.abort()
        def finish():
            self.reply = None
            try:
                if len(raw)<MAX_PAGE:
                    raw.extend(bytes(reply.readAll()))
                status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
                if reply.error()!=QNetworkReply.NetworkError.NoError or status!=200:
                    raise ValueError('The OpenStax page was unavailable or redirected. Open it in your browser and paste an excerpt.')
                self.done.emit(extract(raw,topic),url.toString())
            except ValueError as error:
                self.failed.emit(str(error))
            finally:
                reply.deleteLater()
        reply.readyRead.connect(read)
        reply.finished.connect(finish)

    def cancel(self):
        if self.reply:
            self.reply.abort()
