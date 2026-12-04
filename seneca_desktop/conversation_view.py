"""Native formatted conversation; no JavaScript, resource loading or navigation."""
from .ui import tokens
from .ui.style import chat_styles

from html import escape
import re
from PySide6.QtGui import QColor,QPalette,QTextCursor,QTextDocument,QTextBlockFormat,QTextCharFormat,QImage
from PySide6.QtCore import QMimeData,QUrl,Signal
from PySide6.QtWidgets import QTextBrowser
from .response_format import response_html
from .math_render import MathImages


class ConversationView(QTextBrowser):
    noteSelected = Signal(str)

    def __init__(self,parent=None,*,dark=True):
        super().__init__(parent)
        self.math_images=MathImages() if dark else MathImages((97,66,26))
        self.message_label=tokens.CHAT_LABEL if dark else tokens.CHAT_LIGHT_LABEL
        paper,ink=(tokens.CHAT_PAPER,tokens.CHAT_INK) if dark else (tokens.PAPER,tokens.INK)
        palette=self.palette()
        palette.setColor(QPalette.ColorRole.Base,QColor(paper))
        palette.setColor(QPalette.ColorRole.Text,QColor(ink))
        palette.setColor(QPalette.ColorRole.WindowText,QColor(ink))
        palette.setColor(QPalette.ColorRole.PlaceholderText,QColor(tokens.CHAT_PLACEHOLDER if dark else tokens.MUTED))
        self.setPalette(palette)
        self.setReadOnly(True)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(self.open_note_link)
        if dark:
            self.setObjectName('conversation')
        self.document().setDefaultStyleSheet(chat_styles(dark))

    def open_note_link(self, url):
        if url.scheme() == 'seneca-note' and re.fullmatch(r'[0-9a-f]{32}', url.path()):
            self.noteSelected.emit(url.path())

    def loadResource(self,resource_type,url):
        store=getattr(self,'math_images',None)
        if store is not None and resource_type in (2,QTextDocument.ResourceType.ImageResource):
            asset=store.assets.get(url.toString())
            if asset is not None:return asset.image
        # Only exact generated equation names can resolve. External and model
        # image/file URLs never fall through to Qt's resource loader.
        return None

    def toPlainText(self):
        return _plain_document(self.document(),self.math_images.assets)

    def createMimeDataFromSelection(self):
        document=_InertDocument()
        QTextCursor(document).insertFragment(self.textCursor().selection())
        data=QMimeData();data.setText(_plain_document(document,self.math_images.assets))
        return data

    def clear(self):
        store=getattr(self,'math_images',None)
        if store is not None:
            for key in store.assets:
                self.document().addResource(QTextDocument.ResourceType.ImageResource,QUrl(key),QImage())
            store.clear()
        super().clear()

    def append_message(self,label,text,formatted=False):
        cursor=self.textCursor();cursor.movePosition(QTextCursor.MoveOperation.End)
        plain_block=QTextBlockFormat();plain_char=QTextCharFormat()
        if not self.document().isEmpty():cursor.insertBlock(plain_block,plain_char)
        cursor.setBlockFormat(plain_block);cursor.setCharFormat(plain_char)
        cursor.insertHtml('<p><b style="color:'+self.message_label+'">'+escape(label)+'</b></p>')
        cursor.insertBlock(plain_block,plain_char)
        if formatted:cursor.insertHtml(response_html(text,math_renderer=self.math_images.render))
        else:cursor.insertText(text)
        cursor.insertBlock(plain_block,plain_char)
        self.setTextCursor(cursor);self.ensureCursorVisible()


    def append_tutor_reply(self, label, answer, excerpts):
        if not excerpts:
            self.append_message(label, answer, formatted=True)
            return
        from .source_evidence import reply_evidence
        from .document_core import is_note_excerpt
        notes = {excerpt.citation:excerpt for excerpt in excerpts if is_note_excerpt(excerpt)
                 and re.fullmatch(r'[0-9a-f]{32}', excerpt.document)}
        for index, (paragraph, checks) in enumerate(reply_evidence(answer, excerpts)):
            if paragraph:
                self.append_message(label if index == 0 else 'Continued', paragraph, formatted=True)
            for check in checks:
                title = f'[{check.citation}] {check.status}' if check.citation else check.status
                self.append_message(title, check.passage)
                referenced = notes.get(check.citation)
                if referenced:
                    cursor = self.textCursor()
                    cursor.insertHtml(f'<a href="seneca-note:{referenced.document}">Open [[{escape(referenced.name)}]]</a>')
                    cursor.insertBlock()
                    self.setTextCursor(cursor)


class _InertDocument(QTextDocument):
    def loadResource(self,resource_type,url):return None


def _plain_document(document,assets):
    blocks=[];block=document.begin()
    while block.isValid():
        chunks=[];iterator=block.begin()
        while not iterator.atEnd():
            fragment=iterator.fragment()
            if fragment.isValid():
                fmt=fragment.charFormat()
                asset=assets.get(fmt.toImageFormat().name()) if fmt.isImageFormat() else None
                chunks.append(asset.text if asset is not None else fragment.text())
            iterator+=1
        blocks.append(''.join(chunks).replace('\u2028','\n').replace('\u00a0',' '))
        block=block.next()
    return '\n'.join(blocks)


def spoken_response(text):
    # Share the same formatting interpretation so TTS does not read formatting
    # delimiters aloud. This temporary native document cannot load resources.
    document=_InertDocument();document.setHtml(response_html(text))
    return document.toPlainText().strip()
