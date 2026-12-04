"""Subject/topic study flow: sources, planning, reviewed practice and honest progress."""
import json
from datetime import datetime
from PySide6.QtCore import Qt,QDateTime
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QTabWidget,QWidget,
    QTreeWidget,QTreeWidgetItem,QListWidget,QListWidgetItem,QInputDialog,QMessageBox,QCheckBox,QProgressBar,
    QScrollArea,QLayout,QComboBox,QSpinBox,QDateTimeEdit,QDialogButtonBox,QFormLayout,QFileDialog,QPlainTextEdit,QRadioButton,QButtonGroup,QHeaderView)
from .strings import ADD_CLASS, CLASS_NAME, KEEP_TOPIC_DRAFT, progress_text
from .ui.components import panel_layout
from .theme import role
from .workspace_core import MISSIONS,parse_practice
from .document_core import Excerpt
from .document_core import retrieve
from .practice_learning import BLOOM_PROMPT, interleaved_items


class PracticeSession(QDialog):
    def __init__(self, model, deck, save, parent=None, indices=None, *, mix_limit=None):
        super().__init__(parent)
        self.model, self.save = model, save
        self.index, self.flipped = 0, False
        indices = range(len(deck['items'])) if indices is None else indices
        self.original_items = [(deck, index) for index in indices]
        self.mixed_items = interleaved_items(model.data['decks'], deck, mix_limit) if mix_limit else []
        self.items = self.mixed_items or self.original_items
        self.setWindowModality(Qt.WindowModality.ApplicationModal);self.setWindowTitle('Seneca · Practice');self.resize(580,570)
        layout=QVBoxLayout(self);self.heading=QLabel();self.heading.setTextFormat(Qt.TextFormat.PlainText);self.heading.setWordWrap(True);layout.addWidget(self.heading)
        self.mix = QCheckBox('Mix topics from this class')
        self.mix.setChecked(bool(self.mixed_items))
        self.mix.toggled.connect(self.set_mix)
        layout.addWidget(self.mix)
        self.mix.setVisible(bool(self.mixed_items))
        from .conversation_view import ConversationView
        self.card=ConversationView();self.card.setObjectName('conversation');layout.addWidget(self.card,1)
        self.choices=QWidget();self.choice_layout=QVBoxLayout(self.choices);layout.addWidget(self.choices)
        self.group=QButtonGroup(self);self.status=role(QLabel(),'status');self.status.setWordWrap(True);layout.addWidget(self.status)
        self.check=QPushButton('Check answer');self.check.clicked.connect(self.respond);layout.addWidget(self.check)
        row=QHBoxLayout();self.again=QPushButton('Again');self.again.clicked.connect(lambda:self.record(False));row.addWidget(self.again)
        self.recall=QPushButton('I recalled it');self.recall.clicked.connect(lambda:self.record(True));row.addWidget(self.recall);layout.addLayout(row)
        self.feedback = QPushButton('Show explanation')
        self.feedback.clicked.connect(self.show_explanation)
        self.feedback.hide()
        layout.addWidget(self.feedback)
        self.next=QPushButton('Next');self.next.clicked.connect(self.advance);layout.addWidget(self.next)
        self.source_button = QPushButton('View source excerpts')
        self.source_button.clicked.connect(self.sources)
        layout.addWidget(self.source_button)
        self.render()

    def set_mix(self, enabled):
        self.items = self.mixed_items if enabled and self.mixed_items else self.original_items
        self.index = 0
        self.render()

    def render(self):
        self.flipped=False;self.check.setEnabled(True);self.next.setEnabled(False)
        self.feedback.hide()
        self.deck, item_index = self.items[self.index]
        item = self.deck['items'][item_index]
        kind = self.deck['kind']
        self.excerpts = []
        for value in self.deck.get('sources', []):
            try:
                self.excerpts.append(Excerpt(**value))
            except TypeError:
                continue
        self.source_button.setEnabled(bool(self.excerpts))
        self.heading.setText(self.deck['name']+f' · {self.index+1}/{len(self.items)}\n'+('Answer key reviewed by you' if self.deck['key_reviewed'] else 'Generated/unreviewed answer key · verify against your material'))
        if self.mix.isChecked() and self.deck.get('topic'):
            name = self.model.topic(self.deck['subject'], self.deck['topic'])['name']
            self.heading.setText(self.heading.text() + '\n' + name)
        if item.get('bloom'):
            self.heading.setText(self.heading.text() + '\nThinking skill · ' + item['bloom'])
        self.card.clear();self.card.append_message('QUESTION' if kind=='quiz' else 'FRONT',item['question'] if kind=='quiz' else item['front'],formatted=True);self.status.setText('Answer-key matches and self-reported recall are practice signals, not proof of mastery.')
        for button in self.group.buttons():self.group.removeButton(button);self.choice_layout.removeWidget(button);button.deleteLater()
        if kind=='quiz':
            for index,choice in enumerate(item['choices']):
                from .conversation_view import spoken_response
                button=QRadioButton(spoken_response(choice).replace('&','&&'));button.setAccessibleName('Answer '+str(index+1));self.group.addButton(button,index);self.choice_layout.addWidget(button)
        self.check.setText('Check answer' if kind=='quiz' else 'Show answer');self.choices.setVisible(kind=='quiz');self.again.setVisible(False);self.recall.setVisible(False)
    def respond(self):
        if not self.check.isEnabled():
            return
        _, item_index = self.items[self.index]
        item = self.deck['items'][item_index]
        if self.deck['kind']=='flashcards':
            self.mix.setEnabled(False)
            self.flipped=True;self.card.append_tutor_reply('BACK', item['back'], self.excerpts);self.check.setEnabled(False);self.again.show();self.recall.show();return
        index=self.group.checkedId()
        if index<0:self.status.setText('Choose an answer first.');return
        self.mix.setEnabled(False)
        event=self.model.attempt(self.deck['id'],item_index,index);self.save()
        self.status.setText('Matches the saved answer key.' if event['match'] else 'Does not match the saved answer key.')
        if event['match']:
            self.show_explanation()
        else:
            self.card.append_message('THINK IT THROUGH',
                                     'Which detail in the question could help you check your choice?')
            self.feedback.show()
        self.check.setEnabled(False);self.next.setEnabled(True)
    def show_explanation(self):
        item = self.deck['items'][self.items[self.index][1]]
        self.card.append_tutor_reply('EXPLANATION', item['explanation'], self.excerpts)
        self.feedback.hide()
    def record(self,value):
        if not self.flipped:return
        self.flipped=False
        self.model.attempt(self.deck['id'],self.items[self.index][1],value);self.save();self.again.hide();self.recall.hide();self.next.setEnabled(True)
        self.status.setText('Self-reported recall recorded.' if value else 'Marked for another review.')
    def sources(self):
        from .document_window import SourceWindow
        item=self.deck['items'][self.items[self.index][1]];answer=item.get('explanation',item.get('back',''))
        self.source_window=SourceWindow(self.excerpts,answer,self);self.source_window.show()
    def advance(self):
        if self.index+1>=len(self.items):self.close();return
        self.index+=1;self.render()


class WorkspaceWindow(QWidget):
    def __init__(self, owner):
        super().__init__(owner);self.owner=owner;self.model=owner.workspace();self.refreshing=False;self.request=None;self.undo_operation=None;self.undo_chats=[]
        self.document_scope=None
        layout=panel_layout(self)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        self.build_topics();self.build_documents();self.build_planner();self.build_practice()
        self.status=role(QLabel(''),'status');self.status.setWordWrap(True);layout.addWidget(self.status)
        self.refresh()
    def save(self):
        self.owner.save_workspace();self.refresh_summary();self.topic_changed()
    def selected(self):
        current=self.tree.currentItem();value=current.data(0,Qt.ItemDataRole.UserRole) if current else None
        return tuple(value) if isinstance(value,(tuple,list)) and len(value)==2 else (None,None)
    def selected_subject(self):
        subject,topic=self.selected()
        if subject:return subject
        raise ValueError('Choose or add a subject first.')
    def message(self,error):self.status.setText(str(error))
    def button(self,text,callback,row):
        button=QPushButton(text);button.clicked.connect(callback);row.addWidget(button);return button
    def add_tab(self,widget,title):
        scroll=QScrollArea();scroll.setWidgetResizable(True)
        widget.layout().setContentsMargins(12,12,12,24)
        widget.layout().setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        scroll.setWidget(widget);self.tabs.addTab(scroll,title)

    def build_topics(self):
        widget=QWidget();layout=QVBoxLayout(widget);self.tree=QTreeWidget();self.tree.setHeaderLabels(['Class / topic','Progress']);self.tree.setAccessibleName('Classes and topics');self.tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch);self.tree.header().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents);self.tree.currentItemChanged.connect(self.topic_changed);layout.addWidget(self.tree,1)
        row=QHBoxLayout();self.button('Add subject',self.add_subject,row);self.button('Add topic',self.add_topic,row);self.button('Generate topic plan…',self.generate_topics,row);self.rename_button=self.button('Rename',self.rename_topic,row);layout.addLayout(row)
        row=QHBoxLayout();self.delete_button=self.button('Delete subject / topic…',self.delete_selected,row);self.undo_button=self.button('Undo last deletion',self.undo_delete,row);self.undo_button.setEnabled(False);self.button('Course notes and videos',self.owner.open_courses,row);layout.addLayout(row)
        self.subject_progress=QProgressBar();self.subject_progress.setFormat('Subject activity progress · %p%');layout.addWidget(self.subject_progress)
        self.topic_progress=QProgressBar();self.topic_progress.setFormat('Topic activity progress · %p%');layout.addWidget(self.topic_progress)
        self.missions=[]
        for index,name in enumerate(MISSIONS):
            box=QCheckBox(name);box.toggled.connect(lambda value,i=index:self.mission(i,value));self.missions.append(box);layout.addWidget(box)
        row=QHBoxLayout();row.addWidget(QLabel('My confidence · 0 = not rated'));self.confidence=QSpinBox();self.confidence.setRange(0,5);self.confidence.valueChanged.connect(self.confidence_changed);row.addWidget(self.confidence);self.study_button=self.button('Study this topic',self.study_topic,row);layout.addLayout(row)
        self.evidence=QLabel();self.evidence.setWordWrap(True);layout.addWidget(self.evidence)
        self.summary=QLabel();self.summary.setWordWrap(True);layout.addWidget(self.summary);self.add_tab(widget,'Subjects / progress')
    def build_documents(self):
        widget=QWidget();layout=QVBoxLayout(widget);intro=QLabel('Import selected PDF pages, slide text, or UTF-8 notes. Check sources to attach to this conversation. Each cloud Send includes an exact preview; imports alone make no AI request.');intro.setWordWrap(True);layout.addWidget(intro)
        self.documents=QListWidget();self.documents.setAccessibleName('Selected study sources');layout.addWidget(self.documents,1)
        row=QHBoxLayout();self.button('Import document…',self.import_document,row);self.button('Preview snapshot',self.preview_document,row);self.button('Use checked sources in chat',self.attach_sources,row);self.button('Remove snapshot…',self.remove_document,row);layout.addLayout(row)
        self.add_tab(widget,'Documents / citations')
    def build_planner(self):
        widget=QWidget();layout=QVBoxLayout(widget);self.tasks=QListWidget();self.tasks.setAccessibleName('Assignments and deadlines');self.tasks.itemChanged.connect(self.task_changed);layout.addWidget(self.tasks,1)
        row=QHBoxLayout();self.button('Add assignment',self.add_task,row);self.button('Remove selected…',self.remove_task,row);layout.addLayout(row)
        row=QHBoxLayout();row.addWidget(QLabel('Available today'));self.budget=QSpinBox();self.budget.setRange(5,600);self.budget.setSingleStep(5);self.budget.setValue(90);self.budget.setSuffix(' min');row.addWidget(self.budget);self.button('Build today’s plan',self.plan,row);layout.addLayout(row)
        self.blocks=QListWidget();self.blocks.setAccessibleName('Today study blocks');layout.addWidget(self.blocks,1)
        layout.addWidget(QLabel('Unscheduled assignments · dates need review'))
        self.unscheduled=QListWidget();self.unscheduled.setAccessibleName('Assignments needing deadlines');layout.addWidget(self.unscheduled,1)
        self.button('Set deadline for selected assignment…',self.schedule_assignment,layout)
        self.button('Start selected focus block',self.start_block,layout);self.add_tab(widget,'Daily plan')
    def build_practice(self):
        widget=QWidget();layout=QVBoxLayout(widget);intro=QLabel('Create a set from notes, documents or a pasted web passage. Edit each question and answer before saving it.');intro.setWordWrap(True);layout.addWidget(intro)
        self.decks=QListWidget();self.decks.setAccessibleName('Saved practice decks');layout.addWidget(self.decks,1)
        row=QHBoxLayout();self.kind=QComboBox();self.kind.addItem('Multiple-choice quiz','quiz');self.kind.addItem('Flashcards','flashcards');row.addWidget(self.kind)
        self.count=QSpinBox();self.count.setRange(1,20);self.count.setValue(5);row.addWidget(self.count);self.button('Generate practice…',self.generate_practice,row);layout.addLayout(row)
        row=QHBoxLayout();self.button('Write a flashcard…',self.write_flashcard,row);self.button('Import JSON…',self.import_practice,row);self.button('Start practice',self.start_practice,row);self.button('Review misses / Again',self.review_missed,row);self.button('Delete deck…',self.delete_deck,row);layout.addLayout(row);self.add_tab(widget,'Practice')
    def refresh(self):
        previous=self.selected() if hasattr(self,'tree') else (None,None);self.refreshing=True
        self.tree.clear();chosen=None
        for subject in self.model.data['subjects']:
            item=QTreeWidgetItem([subject['name'],self.activity_count(subject['topics'])]);item.setData(0,Qt.ItemDataRole.UserRole,(subject['id'],None));self.tree.addTopLevelItem(item)
            if previous==(subject['id'],None):chosen=item
            for topic in subject['topics']:
                child=QTreeWidgetItem([topic['name'],self.topic_activity_count(topic)]);child.setData(0,Qt.ItemDataRole.UserRole,(subject['id'],topic['id']));item.addChild(child)
                if previous==(subject['id'],topic['id']):chosen=child
            item.setExpanded(True)
        if chosen:self.tree.setCurrentItem(chosen)
        elif self.tree.topLevelItemCount():self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.documents.clear();study=self.owner.ensure_study()
        for document in self.model.data['documents']:
            if self.document_scope:
                subject,topic=self.document_scope
                if document.get('subject')!=subject or (topic and document.get('topic')!=topic):
                    continue
            item=QListWidgetItem(document['name']+f' · {len(document["pages"])} section(s)');item.setData(Qt.ItemDataRole.UserRole,document['id']);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if document['id'] in study.source_ids else Qt.CheckState.Unchecked);self.documents.addItem(item)
        self.tasks.clear()
        for task in self.model.data['tasks']:
            item=QListWidgetItem(task['name']+f' · {task["minutes"]} min · '+datetime.fromisoformat(task['due']).astimezone().strftime('%b %d %H:%M'));item.setData(Qt.ItemDataRole.UserRole,task['id']);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable);item.setCheckState(Qt.CheckState.Checked if task.get('done') else Qt.CheckState.Unchecked);self.tasks.addItem(item)
        self.unscheduled.clear()
        for subject in self.model.data['subjects']:
            for index,task in enumerate(subject.get('unscheduled',[])):
                item=QListWidgetItem(subject['name']+' · '+task['name']);item.setData(Qt.ItemDataRole.UserRole,(subject['id'],index));self.unscheduled.addItem(item)
        self.decks.clear()
        for deck in self.model.data['decks']:
            item=QListWidgetItem(deck['name']+f' · {len(deck["items"])} '+deck['kind']);item.setData(Qt.ItemDataRole.UserRole,deck['id']);self.decks.addItem(item)
        self.refreshing=False;self.topic_changed();self.refresh_summary()
    def refresh_summary(self):
        attempts=self.model.data['attempts'];matches=sum(bool(a.get('match')) for a in attempts if a.get('kind')=='quiz')
        quizzes=sum(a.get('kind')=='quiz' for a in attempts)
        self.summary.setText('Practice and confidence')
    @staticmethod
    def activity_count(topics):
        return progress_text(sum(len(topic.get('done', [])) for topic in topics), len(MISSIONS)*len(topics))

    @staticmethod
    def topic_activity_count(topic):
        return progress_text(len(topic.get('done', [])), len(MISSIONS)) if topic else ''

    def topic_changed(self,*_):
        subject,topic=self.selected();previous=self.refreshing;self.refreshing=True
        for button in (self.rename_button,self.delete_button,self.study_button):
            button.setEnabled(bool(subject))
        self.subject_progress.setFormat(self.activity_count(self.model.subject(subject)['topics'] if subject else []))
        self.subject_progress.setValue(self.model.progress(subject) if subject else 0)
        record=self.model.topic(subject,topic) if subject and topic else None
        for index,box in enumerate(self.missions):box.setEnabled(record is not None);box.setChecked(bool(record and index in record.get('done',[])))
        self.subject_progress.setVisible(bool(self.subject_progress.format()))
        self.topic_progress.setFormat(self.topic_activity_count(record))
        self.topic_progress.setVisible(record is not None)
        self.topic_progress.setValue(round(100*len(record.get('done',[]))/len(MISSIONS)) if record else 0)
        attempts=[a for a in self.model.data['attempts'] if a.get('topic')==topic and topic and a.get('kind')=='quiz']
        reviewed=[a for a in attempts if a.get('key_reviewed')]
        self.evidence.setText(f'Topic practice · reviewed-key matches {sum(bool(a.get("match")) for a in reviewed)}/{len(reviewed)} · unreviewed-key attempts {len(attempts)-len(reviewed)}')
        self.confidence.setEnabled(record is not None);self.confidence.setValue(record.get('confidence',0) if record else 0);self.refreshing=previous
    def rename_topic(self):
        subject,topic=self.selected()
        if not subject:return
        item=self.model.topic(subject,topic) if topic else self.model.subject(subject)
        value,ok=QInputDialog.getText(self,'Rename topic' if topic else 'Rename subject','Name',text=item['name'])
        if ok:
            from .workspace_core import text
            try:item['name']=text(value,120 if topic else 80);self.save();self.refresh()
            except ValueError as error:self.message(error)

    def delete_selected(self):
        subject,topic=self.selected()
        if not subject:return
        study=self.owner.ensure_study()
        if study.conversation.pending or study.focus.clock.started is not None:self.message('Stop the response or pause focus before deleting a study topic.');return
        item=self.model.topic(subject,topic) if topic else self.model.subject(subject)
        if QMessageBox.question(self,'Delete '+('topic' if topic else 'subject')+'?',item['name']+'\nThe selected notes and topics will be removed. Assignments, source snapshots, practice, videos and conversations are retained without this association. Undo is available until the next deletion or exit.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        from .course_core import delete_scope
        study.persist();self.undo_chats=[]
        for record in study.library.records:
            state=record['state']
            if state.get('subject_id')==subject and (not topic or state.get('topic_id')==topic):
                self.undo_chats.append((record['id'],state.get('subject_id'),state.get('topic_id')))
                if not topic:state['subject_id']=None
                state['topic_id']=None
        self.undo_operation=delete_scope(self.model,subject,topic)
        if study.subject_id==subject and (not topic or study.topic_id==topic):
            if not topic:study.subject_id=None
            study.topic_id=None
        study.persist();self.undo_button.setEnabled(True);self.owner.save_workspace();self.refresh()
        if self.owner.course_view:self.owner.course_view.refresh()
    def undo_delete(self):
        if not self.undo_operation:return
        from .course_core import undo_delete
        try:undo_delete(self.model,self.undo_operation)
        except ValueError as error:self.message(error);return
        study=self.owner.ensure_study()
        for identity,subject,topic in self.undo_chats:
            record=next((r for r in study.library.records if r['id']==identity),None)
            if record and record['state'].get('topic_id') is None and record['state'].get('subject_id') in (None,subject):
                record['state'].update(subject_id=subject,topic_id=topic)
                if study.library.active==identity:study.subject_id=subject;study.topic_id=topic
        study.persist();self.undo_operation=None;self.undo_chats=[];self.undo_button.setEnabled(False);self.save();self.refresh()
    def add_subject(self):
        host = self.owner.home_window()
        dialog = QInputDialog(host)
        dialog.setWindowTitle(ADD_CLASS)
        dialog.setLabelText(CLASS_NAME)
        from .ui.components import role
        accept = dialog.findChild(QDialogButtonBox)
        if accept is not None:
            role(accept.button(QDialogButtonBox.StandardButton.Ok), 'primary')
        if dialog.exec():
            value = dialog.textValue()
            try:self.model.add_subject(value);self.save();self.refresh()
            except ValueError as error:self.message(error)
    def add_topic(self):
        try:subject=self.selected_subject()
        except ValueError as error:self.message(error);return
        value,ok=QInputDialog.getText(self,'Add topic','Topic name')
        if ok:
            try:self.model.add_topic(subject,value);self.save();self.refresh()
            except ValueError as error:self.message(error)
    def mission(self,index,value):
        if self.refreshing:return
        subject,topic=self.selected()
        if subject and topic:self.model.mission(subject,topic,index,value);self.save();self.topic_changed()
    def confidence_changed(self,value):
        if self.refreshing:return
        subject,topic=self.selected()
        if subject and topic:self.model.topic(subject,topic)['confidence']=value;self.save()
    def study_topic(self):
        subject,topic=self.selected()
        if not subject:self.message('Choose a subject or topic first.');return
        study=self.owner.ensure_study()
        if study.conversation.pending or study.focus.clock.started is not None:self.message('Stop the response or pause focus before changing study topics.');return
        match=next((r for r in study.library.records if r['state'].get('subject_id')==subject and r['state'].get('topic_id')==topic and not r['state'].get('brain_note_id')),None)
        name=self.model.topic(subject,topic)['name'] if topic else self.model.subject(subject)['name']
        if study.input.toPlainText().strip() and (match is None or match['id']!=study.library.active):
            self.message(KEEP_TOPIC_DRAFT)
            self.owner.open_study()
            study.set_status(KEEP_TOPIC_DRAFT)
            return False
        if match:study.switch_chat(match['id'])
        else:
            study.new_chat();study.library.rename(study.library.active,name[:80]);study.refresh_history()
            study.subject_id=subject;study.topic_id=topic;study.source_ids=[d['id'] for d in self.model.data['documents'] if d['id'] in self.selected_sources() and d.get('subject') in (None,subject)]
        if not study.input.toPlainText().strip():study.input.setPlainText('Help me understand '+name+'. Start by checking what I already know.')
        study.persist();self.owner.open_study();return True
    def selected_sources(self):return [self.documents.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.documents.count()) if self.documents.item(i).checkState()==Qt.CheckState.Checked]
    def excerpts(self,query):return retrieve(self.model.data['documents'],self.selected_sources(),query)
    def import_document(self,path=None):
        if not isinstance(path,str):path,_=QFileDialog.getOpenFileName(self,'Choose local study material','','Study documents (*.pdf *.pptx *.txt *.md)')
        if not path:return
        from .document_window import DocumentImport
        try:dialog=DocumentImport(path,self)
        except (OSError,ValueError) as error:self.message(error);return
        if dialog.exec()!=QDialog.DialogCode.Accepted or dialog.document is None:return
        subject,topic=self.document_scope or self.selected();dialog.document['subject']=subject;dialog.document['topic']=topic
        self.model.add_document(dialog.document);self.save();self.refresh();self.status.setText('Reviewed source snapshot added locally. Check it and choose Use checked sources before asking about it.')
    def preview_document(self):
        item=self.documents.currentItem()
        if item is not None:self.preview_document_id(item.data(Qt.ItemDataRole.UserRole))

    def preview_document_id(self, identity):
        document=next((d for d in self.model.data['documents'] if d['id']==identity),None)
        if document is None:return
        host=getattr(self.owner,'home',None) or self
        dialog=QDialog(host);dialog.setWindowTitle(document['name']);dialog.resize(650,650);layout=QVBoxLayout(dialog);preview=QPlainTextEdit();preview.setReadOnly(True);preview.setPlainText('Source S'+str(document.get('citation_id','?'))+' · '+document['name']+'\nSnapshot imported: '+str(document.get('imported_at','unknown'))+'\nOriginal SHA-256: '+document['sha256']+'\n\n'+'\n\n'.join('['+p['label']+']\n'+p['text'] for p in document['pages']));layout.addWidget(preview);close=QPushButton('Back');close.clicked.connect(dialog.accept);layout.addWidget(close);dialog.exec()
    def attach_sources(self):
        study=self.owner.ensure_study()
        if self.document_scope and study.subject_id!=self.document_scope[0]:
            if not study.select_class_context(self.document_scope[0]):
                self.status.setText('Finish the current response before changing class context.')
                return
        study.source_ids=self.selected_sources()
        study.persist()
        study.refresh_source_chips()
        self.status.setText(f'{len(study.source_ids)} sources attached. Exact excerpts appear in cloud request review.')
        self.owner.open_study()
    def remove_document(self):
        item=self.documents.currentItem()
        if item is None:return
        if QMessageBox.question(self,'Remove snapshot?','Remove this workspace snapshot? The original file is unchanged. Excerpts already quoted in saved conversations may remain there.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        removed=item.data(Qt.ItemDataRole.UserRole);self.model.data['documents']=[d for d in self.model.data['documents'] if d['id']!=removed]
        for n in self.model.data.get('brain_notes',[]):n['source_ids']=[v for v in n.get('source_ids',[]) if v!=removed]
        self.model.data['knowledge_links']=[e for e in self.model.data.get('knowledge_links',[]) if removed not in (e['from_id'],e['to_id'])];self.save();self.refresh()
        if self.owner.brain:self.owner.brain.save();self.owner.brain.load_current()
    def add_task(self):
        dialog=QDialog(self);dialog.setWindowTitle('Add assignment');form=QFormLayout(dialog)
        from PySide6.QtWidgets import QLineEdit
        name=QLineEdit();form.addRow('Assignment',name);due=QDateTimeEdit(QDateTime.currentDateTime().addDays(1));due.setCalendarPopup(True);form.addRow('Due',due)
        minutes=QSpinBox();minutes.setRange(5,600);minutes.setValue(60);minutes.setSuffix(' min');form.addRow('Estimated remaining work',minutes)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        subject,topic=self.selected()
        try:self.model.add_task(name.text(),due.dateTime().toPython().astimezone().isoformat(),minutes.value(),subject,topic);self.save();self.refresh()
        except ValueError as error:self.message(error)
    def schedule_assignment(self):
        item=self.unscheduled.currentItem()
        if item is None:self.message('Choose an unscheduled assignment first.');return
        subject,index=item.data(Qt.ItemDataRole.UserRole);record=self.model.subject(subject);task=record['unscheduled'][index]
        dialog=QDialog(self);dialog.setWindowTitle('Review assignment deadline');layout=QFormLayout(dialog)
        label=QLabel(task['name']);label.setTextFormat(Qt.TextFormat.PlainText);layout.addRow(label)
        due=QDateTimeEdit(QDateTime.currentDateTime().addDays(1));due.setCalendarPopup(True);layout.addRow('Due · local time',due)
        minutes=QSpinBox();minutes.setRange(5,600);minutes.setValue(task['minutes']);layout.addRow('Estimated minutes',minutes)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addRow(buttons)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        topic=task.get('topic')
        self.model.add_task(task['name'],due.dateTime().toPython().astimezone().isoformat(),minutes.value(),subject,topic)
        record['unscheduled'].pop(index);self.save();self.refresh()

    def task_changed(self,item):
        if self.refreshing:return
        task=next(t for t in self.model.data['tasks'] if t['id']==item.data(Qt.ItemDataRole.UserRole));task['done']=item.checkState()==Qt.CheckState.Checked
        if task['done']:task.setdefault('completed_at',datetime.now().astimezone().isoformat())
        else:task.pop('completed_at',None)
        self.save()
    def remove_task(self):
        item=self.tasks.currentItem()
        if item is None:return
        if QMessageBox.question(self,'Remove assignment?','Remove this assignment from your local plan?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        removed=item.data(Qt.ItemDataRole.UserRole);self.model.data['tasks']=[t for t in self.model.data['tasks'] if t['id']!=removed]
        self.model.data['school_blocks']=[b for b in self.model.data.get('school_blocks',[]) if b.get('done') or b['task']!=removed];self.save();self.refresh()
    def plan(self):
        self.blocks.clear()
        for block in self.model.daily_plan(self.budget.value()):
            item=QListWidgetItem(block['name']+f' · {block["minutes"]} min');item.setData(Qt.ItemDataRole.UserRole,block);self.blocks.addItem(item)
        self.status.setText('Plan built by deadline and available time. Estimates and completed activities do not prove mastery.')
    def start_block(self):
        item=self.blocks.currentItem()
        if item is None:self.message('Build a plan and choose a block first.');return
        study=self.owner.ensure_study()
        if study.focus.clock.started is not None:self.message('Pause or finish your current focus session before starting another.');return
        block=item.data(Qt.ItemDataRole.UserRole)
        task=next((t for t in self.model.data['tasks'] if t['id']==block['task']),None)
        if task is None or task.get('done'):self.message('This assignment changed. Rebuild today’s plan first.');return
        study.focus.minutes.setValue(block['minutes']);study.focus.reset_clock();study.focus.toggle()
        from .workspace_core import key
        self.owner.focus_task={**block,'id':key()};study.set_status('Focus · '+block['name']+f' · {block["minutes"]} minutes');self.status.setText('Focus block started. It is recorded only when the timer completes.');self.owner.open_quick_chat()
    def generate_topics(self):
        try:subject=self.selected_subject()
        except ValueError as error:self.message(error);return
        name=self.model.subject(subject)['name'];prompt='Create a concise topic outline for '+name+'. Use the selected sources if supplied. Return only JSON: {"topics":["topic name", "another topic"]}. At most 40 topics. Do not claim this covers an official syllabus unless supplied.'
        def review(raw):
            value=raw.strip()
            if value.startswith('```'):value=value[value.find('\n')+1:];value=value.rsplit('```',1)[0]
            try:topics=json.loads(value)['topics']
            except (ValueError,KeyError,TypeError):raise ValueError('Use JSON with a topics list.') from None
            if not isinstance(topics,list) or not 1<=len(topics)<=40 or any(not isinstance(t,str) or not t.strip() or len(t)>120 for t in topics):raise ValueError('Use 1–40 topic names, each up to 120 characters.')
            dialog=QDialog(self);dialog.setWindowTitle('Review generated topics');dialog.resize(520,530);layout=QVBoxLayout(dialog);label=QLabel('Add these topics to '+name+'? Review coverage and wording first.');label.setWordWrap(True);layout.addWidget(label);listing=QListWidget();listing.addItems(topics);layout.addWidget(listing)
            buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
            if dialog.exec()==QDialog.DialogCode.Accepted:
                for topic in topics:self.model.add_topic(subject,topic)
                self.save();self.refresh();self.status.setText('Reviewed topics added. No activity or mastery was marked complete.')
        from .study_request import StudyRequest
        self.request=StudyRequest(self.owner.ensure_study(),prompt,self.excerpts(name),review,self);self.request.show()
    def generate_practice(self,*,note_id=None,selection=None):
        if self.request and self.request.isVisible():
            self.request.raise_()
            return
        subject,topic=selection if selection is not None else self.selected()
        note=next((n for n in self.model.data.get('brain_notes',[]) if n['id']==note_id),None)
        name=note['title'] if note else self.model.topic(subject,topic)['name'] if subject and topic else self.model.subject(subject)['name'] if subject else 'Study material'
        from .practice_review import PracticeSources
        sources=PracticeSources(self.model.data,subject,topic,name,set(self.selected_sources()),note_id,self)
        if sources.exec()!=QDialog.DialogCode.Accepted:
            return
        kind=self.kind.currentData()
        template='{"kind":"quiz","items":[{"question":"...","choices":["...","..."],"answer":0,"explanation":"...","bloom":"Apply"}]}' if kind=='quiz' else '{"kind":"flashcards","items":[{"front":"...","back":"..."}]}'
        grounding='Use only claims supported by the supplied excerpts. Cite their bracketed source markers in the answers; use fewer items if the material is too short.' if sources.excerpts else 'No course excerpts were supplied. Use general subject knowledge and do not invent citations.'
        taxonomy = BLOOM_PROMPT if kind == 'quiz' else ''
        prompt=(f'Create up to {self.count.value()} {kind} for {name}. {grounding} {taxonomy}'
                'Write clear questions and plausible choices with exactly one best answer per question. '
                'Use a zero-based quiz answer index. Return only JSON formatted as '+template)
        from .study_request import StudyRequest
        def review(raw):
            if self.review_practice(raw,subject,topic,self.request.submitted_excerpts, require_bloom=True):
                self.request.accept()
        self.request=StudyRequest(self.owner.ensure_study(),prompt,sources.excerpts,review,self)
        self.request.show()

    def write_flashcard(self):
        self.save_practice('flashcards',[{'front':'','back':''}],*self.selected())
    def import_practice(self):
        raw,ok=QInputDialog.getMultiLineText(self,'Import/edit practice JSON','Paste reviewed quiz or flashcard JSON')
        if ok:
            try:self.review_practice(raw,*self.selected())
            except ValueError as error:self.message(error)
    def review_practice(self,raw,subject=None,topic=None,excerpts=None,*,require_bloom=False):
        kind,items=parse_practice(raw)
        return self.save_practice(kind,items,subject,topic,excerpts,require_bloom=require_bloom)

    def save_practice(self,kind,items,subject=None,topic=None,excerpts=None,*,require_bloom=False):
        from dataclasses import asdict
        from .practice_review import PracticeReview
        dialog=PracticeReview(kind,items,excerpts or [],self, require_bloom=require_bloom)
        if dialog.exec()!=QDialog.DialogCode.Accepted:
            return False
        name,questions,reviewed=dialog.validated
        try:
            deck=self.model.add_deck(name,kind,questions,subject,topic,reviewed,[asdict(e) for e in excerpts or []])
        except ValueError as error:
            self.message(error)
            return False
        self.save()
        self.refresh()
        for index in range(self.decks.count()):
            if self.decks.item(index).data(Qt.ItemDataRole.UserRole)==deck['id']:
                self.decks.setCurrentRow(index)
                break
        self.status.setText('Practice saved. Start the selected deck when you’re ready.')
        return True
    def start_practice(self):
        item=self.decks.currentItem()
        if item is None:self.message('Choose a saved practice deck.');return
        deck=next(d for d in self.model.data['decks'] if d['id']==item.data(Qt.ItemDataRole.UserRole));self.practice=PracticeSession(self.model,deck,self.save,self,mix_limit=30);self.practice.show()
    def review_missed(self):
        item=self.decks.currentItem()
        if item is None:self.message('Choose a saved deck first.');return
        identity=item.data(Qt.ItemDataRole.UserRole);deck=next(d for d in self.model.data['decks'] if d['id']==identity)
        latest={}
        for attempt in self.model.data['attempts']:
            if attempt.get('deck')==identity:latest[attempt['item']]=attempt.get('match')
        indices=[i for i in range(len(deck['items'])) if latest.get(i) is False]
        if not indices:self.message('No recorded mismatches or Again cards remain for this deck.');return
        self.practice=PracticeSession(self.model,deck,self.save,self,indices);self.practice.show()

    def delete_deck(self):
        item=self.decks.currentItem()
        if item is None:return
        if QMessageBox.question(self,'Delete practice deck?','Delete this deck? Past practice records remain as activity history.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        self.model.data['decks']=[d for d in self.model.data['decks'] if d['id']!=item.data(Qt.ItemDataRole.UserRole)];self.save();self.refresh()
    def closeEvent(self,event):
        if self.request:self.request.cancel()
        self.save();event.accept()
