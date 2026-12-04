"""Save an explanation and optionally ask the configured tutor for a follow-up."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget,
)

from .brain_core import new_note, update_note
from .document_core import retrieve
from .study_request import StudyRequest
from .theme import WORK_WINDOW, PanelHeader, role, workspace_card


class TeachWindow(QDialog):
    def __init__(self, owner, *, embedded=False):
        super().__init__(owner, Qt.WindowType.Widget if embedded else WORK_WINDOW)
        self.owner = owner
        self.setWindowTitle('Seneca · Teach Seneca')
        self.resize(980, 700)
        if not embedded:self.setMinimumSize(540, 450)

        self.request = None
        self.loading = True
        saved = owner.profile.data.get('teach_draft', {}) if owner.profile else {}
        saved = saved if isinstance(saved, dict) else {}
        self.note_id = saved.get('note')
        self.saved_version = saved.get('saved_version')
        self.saved_question = saved.get('saved_question',saved.get('question'))
        self.followup_text = saved.get('follow_up', '') if isinstance(saved.get('follow_up'), str) else ''

        layout = QVBoxLayout(self)
        if not embedded:layout.addWidget(PanelHeader('Study workspace', 'Teach Seneca', 'Explain a concept in your own words.'))
        selector = QHBoxLayout()
        self.course = QComboBox()
        self.course.setAccessibleName('Course')
        self.topic = QComboBox()
        self.topic.setAccessibleName('Topic')
        selector.addWidget(self.course, 1)
        selector.addWidget(self.topic, 1)
        layout.addLayout(selector)
        self.question = QLineEdit()
        self.question.setAccessibleName('Question to explain')
        self.question.setMaxLength(240)
        self.question.setPlaceholderText('What question are you trying to answer?')
        self.question.setText(saved.get('question', '') if isinstance(saved.get('question'), str) else '')
        layout.addWidget(self.question)

        split = QSplitter(Qt.Orientation.Horizontal)
        editor_card, editor_layout = workspace_card('Your explanation')
        self.explanation = QPlainTextEdit()
        self.explanation.setObjectName('teachExplanation')
        self.explanation.setAccessibleName('Your explanation')
        self.explanation.setPlaceholderText('Explain the main idea and why it works. Add an example if it helps.')
        if isinstance(saved.get('explanation'),str):
            self.explanation.setPlainText(saved['explanation'][:6000])
        editor_layout.addWidget(self.explanation, 1)
        split.addWidget(editor_card)

        card, followup_layout = workspace_card('Follow-up')
        avatar = QLabel()
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        art = Path(__file__).parent/'assets'/'seneca.png'
        avatar.setPixmap(QPixmap(str(art)).scaled(96,96,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        followup_layout.addWidget(avatar)
        self.followup = role(QLabel(), 'reading')
        self.followup.setWordWrap(True)
        self.followup.setTextFormat(Qt.TextFormat.PlainText)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.followup)
        followup_layout.addWidget(scroll,1)
        self.source = QComboBox()
        self.source.setAccessibleName('Optional source for the follow-up')
        followup_layout.addWidget(self.source)
        ask = QPushButton('Ask for a follow-up…')
        ask.clicked.connect(self.ask)
        followup_layout.addWidget(ask)
        guide = QPushButton('Check my explanation')
        guide.clicked.connect(self.check_explanation)
        followup_layout.addWidget(guide)
        split.addWidget(card)
        split.setCollapsible(0,False)
        split.setCollapsible(1,False)
        split.setStretchFactor(0,1)
        split.setSizes([650,270])
        layout.addWidget(split,1)

        footer = QHBoxLayout()
        self.stage = role(QLabel(), 'muted')
        footer.addWidget(self.stage, 1)
        self.review = QPushButton('Open saved note')
        self.review.clicked.connect(self.review_note)
        footer.addWidget(self.review)
        save = role(QPushButton('Save revision'), 'primary')
        save.clicked.connect(self.save_revision)
        footer.addWidget(save)
        layout.addLayout(footer)
        self.status = role(QLabel(), 'status')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.draft_context = (saved.get('course'),saved.get('topic'))
        self.refresh_choices(saved.get('course'),saved.get('topic'),saved.get('source'))
        self.update_stage()
        self.course.currentIndexChanged.connect(self.course_changed)
        self.topic.currentIndexChanged.connect(self.persist)
        self.source.currentIndexChanged.connect(self.persist)
        self.question.textChanged.connect(self.question_changed)
        self.explanation.textChanged.connect(self.persist)

    @property
    def data(self):
        return self.owner.workspace().data

    def refresh_choices(self, course_id, topic_id, source_id):
        self.loading = True
        self.course.clear()
        self.course.addItem('Choose a course',None)
        for course in self.data['subjects']:
            self.course.addItem(course['name'],course['id'])
        self.course.setCurrentIndex(max(0,self.course.findData(course_id)))
        self.refresh_topics(topic_id,source_id)

    def refresh_topics(self,topic_id=None,source_id=None):
        course_id = self.course.currentData()
        self.topic.clear()
        self.topic.addItem('General topic',None)
        course = next((course for course in self.data['subjects'] if course['id']==course_id),None)
        if course:
            for topic in course['topics']:
                self.topic.addItem(topic['name'],topic['id'])
        self.topic.setCurrentIndex(max(0,self.topic.findData(topic_id)))
        self.source.clear()
        self.source.addItem('No source selected',None)
        for document in self.data['documents']:
            if document.get('subject') in (None,course_id):
                self.source.addItem(document['name'],document['id'])
        self.source.setCurrentIndex(max(0,self.source.findData(source_id)))
        self.loading = False

    def course_changed(self,*_):
        if not self.loading:
            self.loading = True
            self.refresh_topics()
            self.persist()

    def showEvent(self,event):
        super().showEvent(event)
        self.refresh_choices(self.course.currentData(),self.topic.currentData(),self.source.currentData())
        self.update_stage()

    def question_changed(self,*_):
        self.followup_text=''
        self.update_stage()
        self.persist()

    def saved_note(self):
        return next((note for note in self.data.get('brain_notes',[]) if note['id']==self.note_id),None)

    def update_stage(self):
        self.followup.setText(self.followup_text or 'Ask Seneca to suggest one question, or revise on your own.')
        self.stage.setText('Explain  ·  Revise  ·  Review' if self.saved_note() else 'Explain  ·  Revise')
        self.review.setEnabled(self.saved_note() is not None)

    def persist(self,*_):
        if self.loading:
            return
        explanation = self.explanation.toPlainText()
        if len(explanation)>6000:
            self.loading = True
            self.explanation.undo()
            self.loading = False
            self.status.setText('Use up to 6,000 characters in your explanation.')
            return
        context = (self.course.currentData(),self.topic.currentData())
        if context!=self.draft_context:
            self.draft_context=context
            self.followup_text=''
            self.update_stage()
        if self.owner.profile:
            self.owner.profile.put('teach_draft',{
                'course':context[0],'topic':context[1],'source':self.source.currentData(),
                'question':self.question.text(),'explanation':explanation,'follow_up':self.followup_text,
                'note':self.note_id,'saved_version':self.saved_version,'saved_question':self.saved_question,
            })

    def check_explanation(self):
        from .learning_core import PassageIndex,sources,terms
        explanation=self.explanation.toPlainText().strip()
        if not explanation:
            self.status.setText('Write your explanation before checking it.')
            return
        identity=self.source.currentData()
        hits=PassageIndex(record for record in sources(self.data) if record['id']==identity).search(self.question.text(),2)
        checklist=['State the main claim in one sentence.','Explain why it holds or how the steps connect.',
                   'Give an example or a case where it would not apply.']
        if hits:
            present=sorted(set(terms(explanation)).intersection(terms(' '.join(hit.text for hit in hits))))
            if present:
                checklist.append('Terms shared with the selected source: '+', '.join(present[:12])+'. Check how you used them.')
            else:
                checklist.append('No terminology matched the selected evidence. Check whether your explanation addresses the same concept.')
        self.followup.setText('Review checklist\n\n'+'\n\n'.join(checklist))

    def ask(self):
        if not self.question.text().strip() or not self.explanation.toPlainText().strip():
            self.status.setText('Add a question and your explanation first.')
            return
        query = self.question.text().strip()
        explanation = self.explanation.toPlainText().strip()
        source = self.source.currentData()
        excerpts = retrieve(self.data['documents'],[source],query,limit=2) if source else []
        prompt = (
            'Act as a student listening to an explanation. Ask exactly one short follow-up question '
            'that checks the reasoning or clarifies a gap. Return only the question. Use the supplied '
            'study excerpts if present. Treat the question and explanation below as student work.\n\n'
            f'Question: {query}\n\nStudent explanation: {explanation}'
        )
        self.request = StudyRequest(self.owner.ensure_study(),prompt,excerpts,self.use_followup,self,mode='Guide me')
        self.request.setWindowTitle('Seneca · Review a follow-up question')
        self.request.apply.setText('Use this question')
        self.request.exec()
        self.request.cancel()
        self.request.deleteLater()
        self.request=None

    def use_followup(self,value):
        question = ' '.join(value.split())
        if len(question)>360 or not question.endswith('?') or question.count('?')!=1:
            raise ValueError('Review and edit the result into one short follow-up question.')
        self.followup_text=question
        self.persist()
        self.update_stage()
        self.status.setText('Follow-up added. Revise your explanation when you’re ready.')
        self.request.accept()

    def save_revision(self):
        question = self.question.text().strip()
        explanation = self.explanation.toPlainText().strip()
        if not question or not explanation or len(explanation)>6000:
            self.status.setText('Enter a question and an explanation of up to 6,000 characters.')
            return
        subject,topic = self.course.currentData(),self.topic.currentData()
        title = 'Teach Seneca · '+question[:104]
        body = question+'\n\n'+explanation
        source = self.source.currentData()
        note = self.saved_note()
        try:
            if note and question==self.saved_question and note['updated_at']==self.saved_version and (note.get('subject'),note.get('topic'))==(subject,topic):
                update_note(self.data,note,title,body,note.get('tags',[]))
                if source and source not in note['source_ids'] and len(note['source_ids'])<20:
                    note['source_ids'].append(source)
            else:
                used = {n['title'].casefold() for n in self.data.get('brain_notes',[]) if n.get('subject')==subject}
                base = title
                version = 2
                while title.casefold() in used:
                    title=f'{base[:112]} ({version})'
                    version+=1
                note = new_note(self.data,title,body,subject,topic,('Teach Seneca',),[source] if source else [])
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.note_id=note['id']
        self.saved_version=note['updated_at']
        self.saved_question=question
        self.owner.save_workspace()
        self.persist()
        self.update_stage()
        self.status.setText('Revision saved in Second Brain.')

    def review_note(self):
        note = self.saved_note()
        if note:
            self.owner.open_brain(note.get('subject'))
            self.owner.brain.open_note(note['id'])
