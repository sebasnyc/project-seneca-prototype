"""Editable practice review and explicit source selection."""
from uuid import uuid4

from PySide6.QtCore import Qt,QUrl,QUrlQuery
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,QComboBox,QDialog,QDialogButtonBox,QFormLayout,QHBoxLayout,
    QLabel,QLineEdit,QListWidget,QListWidgetItem,QPlainTextEdit,QPushButton,
    QScrollArea,QSplitter,QStackedWidget,QVBoxLayout,QWidget,
)

from .document_core import Excerpt,citation_check,context,retrieve
from .theme import role
from .workspace_core import text,validate_practice


class PracticeSources(QDialog):
    def __init__(self, data, subject, topic, title, checked, note_id, parent):
        super().__init__(parent)
        self.data=data
        self.title=title
        self.setWindowTitle('Practice source material')

        self.resize(680,590)
        layout=QVBoxLayout(self)
        heading=role(QLabel(title),'cardTitle')
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(QLabel('Choose the saved material to use for this practice set.'))
        self.items=QListWidget()
        self.items.setAccessibleName('Selected practice materials')
        for field,prefix in [('documents','Document'),('brain_notes','Note')]:
            for record in data.get(field,[]):
                if subject and record.get('subject') not in (None,subject):
                    continue
                if topic and record.get('topic') not in (None,topic):
                    continue
                item=QListWidgetItem(prefix+' · '+(record.get('name') or record['title']))
                item.setData(Qt.ItemDataRole.UserRole,(field,record['id']))
                item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if record['id'] in (checked if field=='documents' else {note_id}) else Qt.CheckState.Unchecked)
                self.items.addItem(item)
        layout.addWidget(self.items,1)
        web=QPushButton('Find practice material in browser…')
        web.setToolTip('Opens a web search that includes the topic name.')
        web.clicked.connect(self.search_web)
        layout.addWidget(web)
        self.page=QLineEdit()
        self.page.setMaxLength(255)
        self.page.setPlaceholderText('Web page title or link (optional)')
        row=QHBoxLayout()
        row.addWidget(self.page,1)
        self.fetch=QPushButton('Load OpenStax exercises')
        self.fetch.clicked.connect(self.fetch_exercises)
        row.addWidget(self.fetch)
        screen=QPushButton('From screen…')
        screen.clicked.connect(self.use_screen)
        row.addWidget(screen)
        layout.addLayout(row)
        from .open_practice import OpenPractice
        self.fetcher=OpenPractice(self)
        self.fetcher.done.connect(self.received_exercises)
        self.fetcher.failed.connect(self.fetch_failed)
        self.passage=QPlainTextEdit()
        self.passage.setPlaceholderText('Paste a relevant web passage or a question you have permission to reuse.')
        self.passage.setMaximumHeight(110)
        layout.addWidget(self.passage)
        self.status=role(QLabel('The selected material appears in the request review before cloud sharing.'),'muted')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Continue to generation')
        buttons.accepted.connect(self.confirm)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.excerpts=[]

    def search_web(self):
        url=QUrl('https://www.google.com/search')
        query=QUrlQuery()
        query.addQueryItem('q',self.title[:160]+' practice questions open educational resources')
        url.setQuery(query)
        if not QDesktopServices.openUrl(url):
            self.status.setText('Could not open a browser. You can paste a passage below.')

    def fetch_exercises(self):
        from .open_practice import page_url
        try:
            url=page_url(self.page.text())
        except ValueError as error:
            self.status.setText(str(error));return
        if self.passage.toPlainText().strip() and not self.replace_passage():return
        self.fetch.setEnabled(False)
        self.status.setText('Reading the selected public OpenStax page…')
        self.fetcher.start(url.toString(),self.title)

    def received_exercises(self,text_value,link):
        self.fetch.setEnabled(True)
        self.passage.setPlainText(text_value)
        self.page.setText(link)
        self.status.setText('OpenStax exercises loaded. Review the text and keep the link for attribution.')

    def fetch_failed(self,message):
        self.fetch.setEnabled(True)
        self.status.setText(message)

    def replace_passage(self):
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(self,'Replace current excerpt?','Replace the text already in the source box?')==QMessageBox.StandardButton.Yes

    def use_screen(self):
        from .screen_context import ScreenContext
        if self.passage.toPlainText().strip() and not self.replace_passage():return
        dialog=ScreenContext(self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            result=dialog.result_text
            if len(result)>6000:
                self.status.setText('Shorten the selected text to at most 6,000 characters.');return
            self.passage.setPlainText(result)
            self.page.setText('Reviewed screen text')
        dialog.deleteLater()

    def done(self,result):
        self.fetcher.cancel()
        super().done(result)

    def confirm(self):
        passage=self.passage.toPlainText().strip()
        if len(passage)>6000:
            self.status.setText('Use an excerpt of up to 6,000 characters.')
            return
        picked={'documents':set(),'brain_notes':set()}
        for index in range(self.items.count()):
            item=self.items.item(index)
            if item.checkState()==Qt.CheckState.Checked:
                field,identity=item.data(Qt.ItemDataRole.UserRole)
                picked[field].add(identity)
        docs=retrieve(self.data['documents'],picked['documents'],self.title,limit=4)
        notes=[]
        for note in self.data.get('brain_notes',[]):
            if note['id'] in picked['brain_notes'] and note['body'].strip():
                notes.append(Excerpt('D'+note['id'][:8]+' p.1',note['id'],note['title'],1,'Saved note',note['body'][:1800]))
        supplied=[]
        if passage:
            identity=uuid4().hex
            supplied.append(Excerpt('D'+identity[:8]+' p.1',identity,self.page.text().strip() or 'Pasted web excerpt',1,'Selected excerpt',passage))
        # Keep every shown excerpt intact and within the tutor's input budget.
        self.excerpts=[]
        for excerpt in supplied+notes[:3]+docs:
            if len(self.excerpts)<6 and len(context(self.excerpts+[excerpt]))<=13500:
                self.excerpts.append(excerpt)
        self.accept()


class PracticeReview(QDialog):
    def __init__(self,kind,items,excerpts,parent,*,require_bloom=False):
        super().__init__(parent)
        self.kind=kind
        self.require_bloom = require_bloom and kind == 'quiz'
        self.excerpts=excerpts
        self.entries=[]
        self.validated=None
        self.setWindowTitle('Review and edit practice')

        self.resize(820,635)
        layout=QVBoxLayout(self)
        self.name=QLineEdit('Quiz' if kind=='quiz' else 'Flashcards')
        self.name.setAccessibleName('Deck name')
        self.name.setMaxLength(80)
        layout.addWidget(self.name)
        panels=QSplitter(Qt.Orientation.Horizontal)
        self.navigation=QListWidget()
        self.navigation.setAccessibleName('Questions and cards')
        panels.addWidget(self.navigation)
        self.pages=QStackedWidget()
        for i,item in enumerate(items):
            page=QWidget()
            form=QFormLayout(page)
            question=QPlainTextEdit(item.get('question',item.get('front','')))
            question.setAccessibleName('Question' if kind=='quiz' else 'Card front')
            question.setFixedHeight(75)
            form.addRow('Question' if kind=='quiz' else 'Front',question)
            choices=[]
            correct=None
            bloom = None
            if kind=='quiz':
                for index,choice in enumerate(item['choices']):
                    edit=QLineEdit(choice)
                    edit.setMaxLength(1000)
                    form.addRow(f'Choice {index+1}',edit)
                    choices.append(edit)
                correct=QComboBox()
                correct.addItems([f'Choice {index+1}' for index in range(len(choices))])
                correct.setCurrentIndex(item['answer'])
                form.addRow('Correct answer',correct)
                from .practice_learning import BLOOM_LEVELS
                bloom = QComboBox()
                bloom.addItem('Choose a level' if self.require_bloom else 'Unlabeled', '')
                for level in BLOOM_LEVELS:
                    bloom.addItem(level, level)
                bloom.setCurrentIndex(max(0, bloom.findData(item.get('bloom'))))
                form.addRow('Bloom level', bloom)
            answer=QPlainTextEdit(item.get('explanation',item.get('back','')))
            answer.setAccessibleName('Answer explanation' if kind=='quiz' else 'Card back')
            answer.setMinimumHeight(100)
            form.addRow('Explanation' if kind=='quiz' else 'Back',answer)
            scroll=QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.pages.addWidget(scroll)
            self.navigation.addItem(f'{"Question" if kind=="quiz" else "Card"} {i+1}')
            self.entries.append((question,choices,correct,answer,bloom))
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.setCurrentRow(0)
        panels.addWidget(self.pages)
        if excerpts:
            source=QPlainTextEdit()
            source.setObjectName('sourcePassage')
            source.setAccessibleName('Passages used to generate this deck')
            source.setReadOnly(True)
            source.setPlainText('\n\n'.join(f'[{e.citation}] {e.name} · {e.label}\n{e.text}' for e in excerpts))
            panels.addWidget(source)
        panels.setSizes([110,440,235])
        layout.addWidget(panels,1)
        self.checked=QCheckBox('I checked these answers against my materials')
        layout.addWidget(self.checked)
        self.status=role(QLabel('Edit the wording and answers before saving.'),'status')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.confirm)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def confirm(self):
        items=[]
        for index,(question,choices,correct,answer,bloom) in enumerate(self.entries):
            if self.kind=='quiz':
                if self.require_bloom and not bloom.currentData():
                    self.navigation.setCurrentRow(index)
                    self.status.setText('Choose a Bloom level for each generated question.')
                    bloom.setFocus()
                    return
                items.append({'question':question.toPlainText(),'choices':[edit.text() for edit in choices],
                    'answer':correct.currentIndex(),'explanation':answer.toPlainText(),'bloom':bloom.currentData()})
            else:
                items.append({'front':question.toPlainText(),'back':answer.toPlainText()})
        try:
            name=text(self.name.text(),80)
            validated=validate_practice(self.kind,items)
        except ValueError as error:
            self.status.setText(str(error))
            return
        combined='\n'.join(item.get('explanation',item.get('back','')) for item in validated)
        if self.checked.isChecked() and citation_check(combined,self.excerpts)[1]:
            self.status.setText('A citation points outside the selected material. Correct it or leave the answers unreviewed.')
            return
        self.validated=name,validated,self.checked.isChecked()
        self.accept()
