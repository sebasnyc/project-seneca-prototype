"""Student pilot tools with reviewed imports and explicit sync."""
from datetime import datetime
import json
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,QDialog,QFileDialog,QHBoxLayout,QInputDialog,QLabel,QListWidget,
    QMessageBox,QSpinBox,QTabWidget,QVBoxLayout,QWidget,
)

from .brain_core import new_note
from .daily_core import instant
from .exchange_files import read_selected
from .learning_window import button,editor,row_item,selection
from .profile import ProfileError
from .pilot_core import (
    EMPTY_REVISION,apply_deadline,csl_references,deadline_changes,deadline_rows,
    exam_seed,fingerprint,grade_exam,publish_sync,sync_heads,
)
from .theme import PanelHeader, WORK_WINDOW, role
from .workspace_core import key


class PilotWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,WORK_WINDOW)
        self.owner = owner
        self.setWindowTitle('Seneca · Exam and research')
        self.resize(835,680)

        layout = QVBoxLayout(self)
        layout.addWidget(PanelHeader('Study workspace','Exam and research',''))
        self.course = QComboBox()
        self.course.setAccessibleName('Course for exam, reference notes and deadlines')
        layout.addWidget(self.course)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs,1)
        self.status = role(QLabel(),'status')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.build_exam()
        self.build_research()
        self.build_deadlines()
        self.build_sync()
        self.exam_timer = QTimer(self)
        self.exam_timer.setInterval(1000)
        self.exam_timer.timeout.connect(self.tick)
        self.exam_timer.start()
        self.refresh()

    @property
    def model(self):
        return self.owner.workspace()

    @property
    def data(self):
        return self.model.data

    def page(self,title):
        widget=QWidget()
        layout=QVBoxLayout(widget)
        self.tabs.addTab(widget,title)
        return layout

    def refresh(self,subject=None,page=None):
        wanted = subject or self.course.currentData()
        self.course.clear()
        self.course.addItem('All courses',None)
        for course in self.data['subjects']:
            self.course.addItem(course['name'],course['id'])
        self.course.setCurrentIndex(max(0,self.course.findData(wanted)))
        if page is not None:
            self.tabs.setCurrentIndex(page)
        self.render_exam()
        self.render_references()

    def status_text(self,message):
        self.status.setText(str(message))

    def exam(self):
        exams = self.data.get('mock_exams',[])
        return exams[-1] if exams else None

    def build_exam(self):
        layout=self.page('Mock exam')
        row=QHBoxLayout()
        self.duration=QComboBox()
        for n in (15,30,60):
            self.duration.addItem(f'{n} minutes',n)
        row.addWidget(self.duration)
        self.count=QSpinBox()
        self.count.setRange(1,30)
        self.count.setValue(12)
        self.count.setAccessibleName('Number of exam questions')
        row.addWidget(self.count)
        button(row,'Start mock exam…',self.start_exam)
        self.clock=role(QLabel(),'section')
        row.addWidget(self.clock,1)
        layout.addLayout(row)
        self.questions=QListWidget()
        self.questions.setAccessibleName('Exam question navigator')
        self.questions.currentRowChanged.connect(self.render_question)
        layout.addWidget(self.questions,1)
        self.choices=QListWidget()
        self.choices.setAccessibleName('Answer choices')
        self.choices.currentRowChanged.connect(self.choose)
        layout.addWidget(self.choices,1)
        self.explanation=editor('Answer explanations and topic review',read_only=True)
        layout.addWidget(self.explanation,1)
        row=QHBoxLayout()
        self.submit_button=button(row,'Finish and review…',self.submit)
        self.coach_button=button(row,'Review this topic',self.review_topic)
        layout.addLayout(row)
        self.reviewing=False

    def start_exam(self):
        if self.exam() and not self.exam()['finished']:
            self.status_text('Finish the current exam before starting another.')
            return
        try:
            item=exam_seed(self.data,self.course.currentData(),self.duration.currentData(),self.count.value())
        except ValueError as error:
            self.status_text(error)
            return
        fresh=sum(q['unseen'] for q in item['questions'])
        prompt=f"There are {len(item['questions'])} reviewed questions, {fresh} unseen in your attempt history. The timer continues if this window closes. Start?"
        if QMessageBox.question(self,'Start mock exam?',prompt)!=QMessageBox.StandardButton.Yes:
            return
        exams=self.data.setdefault('mock_exams',[])
        exams.append(item)
        del exams[:-40]
        self.owner.save_workspace()
        self.render_exam()

    def tick(self):
        item=self.exam()
        left=0
        if item and not item['finished']:
            left=max(0,int((datetime.fromisoformat(item['expires'])-instant()).total_seconds()))
            if not left:
                self.finish_exam()
        self.clock.setText(f'{left//60:02d}:{left%60:02d}' if item and not item['finished'] else '')

    def render_exam(self):
        item=self.exam()
        active=max(0,self.questions.currentRow())
        self.questions.blockSignals(True)
        self.questions.clear()
        if item:
            for i,entry in enumerate(item['questions']):
                state='Answered' if entry['choice'] is not None else 'Unanswered'
                if item['finished']:
                    state='Matched' if entry['choice']==entry['snapshot']['answer'] else 'Review'
                row_item(self.questions,f"{i+1}. {state} · {entry['snapshot']['question'][:110]}",i)
            self.questions.setCurrentRow(min(active,self.questions.count()-1))
        self.questions.blockSignals(False)
        self.submit_button.setEnabled(bool(item and not item['finished']))
        self.render_question()
        if item and item['finished']:
            self.status_text(f"{item['finished']['key_matches']} of {item['finished']['items']} answers matched the reviewed keys.")

    def render_question(self,*_):
        self.reviewing=True
        self.choices.clear()
        self.explanation.clear()
        item=self.exam()
        index=selection(self.questions)
        if item and index is not None:
            entry=item['questions'][index]
            snap=entry['snapshot']
            for i,ch in enumerate(snap['choices']):
                row_item(self.choices,ch,i)
            self.choices.setCurrentRow(entry['choice'] if entry['choice'] is not None else -1)
            if item['finished']:
                topics={t['id']:t['name'] for c in self.data['subjects'] for t in c['topics']}
                topic=topics.get(entry['topic'],'General review')
                self.explanation.setPlainText(snap['question']+'\n\n'+topic+'\nReviewed answer · '+snap['choices'][snap['answer']]+'\n\n'+snap['explanation'])
            else:
                self.explanation.setPlainText(snap['question'])
        self.choices.setEnabled(bool(item and not item['finished']))
        self.coach_button.setEnabled(bool(item and item['finished'] and index is not None))
        self.reviewing=False

    def review_topic(self):
        item=self.exam()
        index=selection(self.questions)
        if item and item['finished'] and index is not None:
            self.owner.open_learning('gaps',item['subject'],item['questions'][index]['topic'])

    def choose(self,index):
        item=self.exam()
        active=selection(self.questions)
        if not self.reviewing and item and active is not None and not item['finished'] and index>=0:
            if instant()>=datetime.fromisoformat(item['expires']):
                self.finish_exam()
                return
            item['questions'][active]['choice']=index
            self.owner.save_workspace()
            current=self.questions.currentItem()
            current.setText(current.text().replace('Unanswered · ','Answered · ',1))

    def submit(self):
        if self.exam() and QMessageBox.question(self,'Finish this exam?', 'Any unanswered questions will be marked for review.')==QMessageBox.StandardButton.Yes:
            self.finish_exam()

    def finish_exam(self):
        item=self.exam()
        if item and not item['finished']:
            grade_exam(item,self.model)
            self.owner.save_workspace()
            self.render_exam()

    def build_research(self):
        layout=self.page('Research library')
        row=QHBoxLayout()
        button(row,'Import Zotero CSL JSON…',self.import_references)
        button(row,'Open selected DOI',self.open_doi)
        button(row,'Save an exact quote…',self.attach_quote)
        layout.addLayout(row)
        self.references=QListWidget()
        self.references.setAccessibleName('Research references')
        self.references.currentItemChanged.connect(self.show_reference)
        layout.addWidget(self.references,1)
        self.reference_text=editor('Bibliographic details',read_only=True)
        layout.addWidget(self.reference_text,1)

    def import_references(self):
        path,_=QFileDialog.getOpenFileName(self,'Choose Zotero CSL JSON','','JSON (*.json)')
        if not path:
            return
        try:
            rows=csl_references(read_selected(path,{'.json'},1024*1024))
            existing=self.data.setdefault('research_references',[])
            known={(r['doi'].casefold() or r['title'].casefold()) for r in existing}
            fresh=[]
            for record in rows:
                identity=record['doi'].casefold() or record['title'].casefold()
                if identity not in known:
                    fresh.append(record)
                    known.add(identity)
            if len(existing)+len(fresh)>500:
                raise ValueError('This library holds up to 500 references.')
            if fresh and QMessageBox.question(self,'Import reference metadata?',f'Add {len(fresh)} titles and bibliographic records locally?')==QMessageBox.StandardButton.Yes:
                existing.extend(fresh)
                self.owner.save_workspace()
                self.render_references()
        except (ValueError,TypeError,OSError) as error:
            self.status_text(error)

    def render_references(self):
        self.references.clear()
        for record in self.data.get('research_references',[]):
            row_item(self.references,record['title'],record['id'])

    def reference(self):
        return next((r for r in self.data.get('research_references',[]) if r['id']==selection(self.references)),None)

    def show_reference(self,*_):
        record=self.reference()
        self.reference_text.setPlainText('\n'.join(str(record[k] or '') for k in ('title','authors','year','doi')) if record else '')

    def open_doi(self):
        record=self.reference()
        if record and record['doi']:
            QDesktopServices.openUrl(QUrl('https://doi.org/'+record['doi']))

    def attach_quote(self):
        record=self.reference()
        if not record:
            return
        from .learning_core import sources
        records=[r for r in sources(self.data) if any(p['text'].strip() for p in r['pages'])]
        labels=[f"{i+1}. {r['name']}" for i,r in enumerate(records)]
        if not labels:
            self.status_text('Import a document or save a note with the source text first.')
            return
        label,ok=QInputDialog.getItem(self,'Choose saved source','Source with the exact words',labels,editable=False)
        if not ok:
            return
        source=records[labels.index(label)]
        pages=[p for p in source['pages'] if p['text'].strip()]
        labels=[f"{p['number']} · {p['label']}" for p in pages]
        label,ok=QInputDialog.getItem(self,'Choose source page','Page or section',labels,editable=False)
        if not ok:
            return
        page=pages[labels.index(label)]
        dialog=QDialog(self)
        dialog.setWindowTitle('Select the exact quote')
        dialog.resize(680,500)
        layout=QVBoxLayout(dialog)
        passage=editor('Choose exact text in this page',read_only=True)
        passage.setPlainText(page['text'])
        layout.addWidget(passage,1)
        button(layout,'Save selected words as a note',dialog.accept)
        button(layout,'Back',dialog.reject)
        if dialog.exec()!=QDialog.DialogCode.Accepted:
            return
        exact=passage.textCursor().selectedText().replace('\u2029','\n')
        if not exact.strip() or len(exact)>8000 or exact not in page['text']:
            self.status_text('Select a matching passage of up to 8,000 characters.')
            return
        source_ids=[source['id']] if any(d['id']==source['id'] for d in self.data['documents']) else []
        label=' · '.join(str(record[k]) for k in ('authors','year','title','doi') if record[k])
        body=exact+'\n\nReference\n'+label+'\n\nQuoted from '+source['name']+' · '+page['label']
        note=new_note(self.data,'Research quote · '+key()[:8],body,self.course.currentData(),tags=('research',),source_ids=source_ids)
        self.owner.save_workspace()
        self.owner.open_brain(note['subject'])
        self.owner.brain.open_note(note['id'])

    def build_deadlines(self):
        layout=self.page('Deadline inbox')
        label=QLabel('Use a course deadline export. Review each changed time before it reaches the planner.')
        label.setWordWrap(True)
        layout.addWidget(label)
        button(layout,'Read calendar snapshot (.ics)…',self.read_deadlines)
        self.deadlines=QListWidget()
        self.deadlines.setAccessibleName('Proposed calendar changes')
        self.deadlines.currentItemChanged.connect(self.preview_deadline)
        layout.addWidget(self.deadlines,1)
        self.deadline_preview=editor('Old and new assignment deadline',read_only=True)
        layout.addWidget(self.deadline_preview,1)
        button(layout,'Apply selected change…',self.apply_deadline)
        self.deadline_rows=[]

    def read_deadlines(self):
        path,_=QFileDialog.getOpenFileName(self,'Choose a deadline snapshot','','iCalendar (*.ics)')
        if not path:
            return
        name,ok=QInputDialog.getText(self,'Identify this feed','Use the same label for later snapshots',text=Path(path).stem[:80])
        if not ok:
            return
        try:
            rows,ignored=deadline_rows(read_selected(path,{'.ics'}),name)
            self.deadline_rows=rows
            self.render_deadlines()
            self.status_text(f'{self.deadlines.count()} changes to review. {ignored} unsupported events were skipped.')
        except (ValueError,OSError) as error:
            self.status_text(error)

    def render_deadlines(self):
        self.deadlines.clear()
        for row in deadline_changes(self.data,self.deadline_rows):
            item=row_item(self.deadlines,row['change']+' · '+row['name'],row['external'])
            if row['change']=='New':
                item.setToolTip('Requires review before entering the planner.')

    def selected_deadline(self):
        return next((r for r in deadline_changes(self.data,self.deadline_rows) if r['external']==selection(self.deadlines)),None)

    def preview_deadline(self,*_):
        row=self.selected_deadline()
        def show(raw):
            return datetime.fromisoformat(raw).astimezone().strftime('%a %b %d, %Y at %I:%M %p') if raw else 'No due time'
        if row:
            before=show(row['old']['due']) if row['old'] else 'New assignment'
            after=show(row['due']) if row['due'] else 'Cancelled in the selected export'
            self.deadline_preview.setPlainText(f"{row['name']}\n\nCurrent\n{before}\n\nProposed\n{after}")
        else:
            self.deadline_preview.clear()

    def apply_deadline(self):
        row=self.selected_deadline()
        if row and QMessageBox.question(self,'Apply reviewed deadline change?',self.deadline_preview.toPlainText())==QMessageBox.StandardButton.Yes:
            try:
                apply_deadline(self.model,row,self.course.currentData())
                self.owner.save_workspace()
                self.render_deadlines()
                self.status_text('Applied the selected change to your assignments.')
            except ValueError as error:
                self.status_text(error)

    def build_sync(self):
        layout=self.page('Encrypted sync')
        label=QLabel('Choose a folder you can open on both devices. Each published revision is password encrypted. Provider keys and device preferences stay on each device.')
        label.setWordWrap(True)
        layout.addWidget(label)
        self.folder_label=QLabel()
        self.folder_label.setTextFormat(Qt.TextFormat.PlainText)
        self.folder_label.setWordWrap(True)
        layout.addWidget(self.folder_label)
        row=QHBoxLayout()
        button(row,'Choose sync folder…',self.choose_folder)
        button(row,'Publish revision…',self.publish)
        button(row,'Review latest revision…',self.pull)
        layout.addLayout(row)
        self.sync_info=editor('Sync status',read_only=True)
        layout.addWidget(self.sync_info,1)
        self.render_sync()

    def sync_state(self):
        return self.owner.profile.data.get('study_sync',{}) if self.owner.profile else {}

    def choose_folder(self):
        if self.owner.profile is None:
            self.status_text('Sync requires a protected Windows or Mac profile.')
            return
        folder=QFileDialog.getExistingDirectory(self,'Choose a local shared-folder location')
        if folder:
            value=self.sync_state()
            if value.get('folder')!=folder:
                self.owner.profile.put('study_sync',{'folder':folder})
            self.render_sync()

    def render_sync(self):
        folder=self.sync_state().get('folder')
        self.folder_label.setText(folder or 'No shared folder selected.')
        if folder:
            try:
                heads=sync_heads(folder)
                summary=('This folder has concurrent revisions. Review each copy before combining them.' if len(heads)>1 else
                         'A password-protected study revision is available.' if heads else 'This folder has no sync revisions yet.')
            except (OSError,ValueError) as error:
                summary=str(error)
            self.sync_info.setPlainText(summary)

    def backup_window(self):
        from .backup_window import BackupWindow
        return BackupWindow(self.owner)

    def publish(self):
        state=self.sync_state()
        folder=state.get('folder')
        if not folder:
            self.status_text('Choose a shared folder first.')
            return
        try:
            if self.owner.updater.busy() or not self.owner.save_all():
                raise ValueError('Finish active work and save before publishing.')
            backup=self.backup_window()
            password=backup.password(True)
            backup.deleteLater()
            if password is None:
                return
            heads=sync_heads(folder)
            if len(heads)>1 and QMessageBox.question(self,'Publish combined work?',
                'All current shared revisions must have been reviewed here. This puts a new encrypted copy of your current study work at the top of the folder.')!=QMessageBox.StandardButton.Yes:
                return
            data=self.owner.profile.data
            digest=fingerprint(data)
            revision=publish_sync(folder,data,password,state.get('revision',EMPTY_REVISION),state.get('reviewed',[]))
            self.owner.profile.put('study_sync',{'folder':folder,'revision':revision,'local_digest':digest})
            self.owner.profile.flush()
            self.render_sync()
            self.status_text('Encrypted revision published.')
        except (OSError,ValueError) as error:
            self.status_text(error)

    def pull(self):
        state=self.sync_state()
        folder=state.get('folder')
        if not folder:
            self.status_text('Choose a shared folder first.')
            return
        backup=None
        try:
            heads=sync_heads(folder)
            if not heads:
                raise ValueError('This folder has no encrypted revisions.')
            revision,path=heads[0]
            if len(heads)>1:
                labels=[f"{i+1}. {datetime.fromtimestamp(p.stat().st_mtime).strftime('%b %d %H:%M')}" for i,(_,p) in enumerate(heads)]
                choice,ok=QInputDialog.getItem(self,'Concurrent revisions','Choose one to review',labels,editable=False)
                if not ok:
                    return
                revision,path=heads[labels.index(choice)]
            if revision==state.get('revision') or revision in state.get('reviewed',[]):
                self.status_text('This revision is already active here.')
                return
            if self.owner.updater.busy() or not self.owner.save_all():
                raise ValueError('Finish active work and save before pulling.')
            backup=self.backup_window()
            password=backup.password(False)
            if password is None:
                return
            from .backup_core import read_backup
            from .notebook_sync import common_revision, merge_notes
            imported = read_backup(str(path), password)
            profile = self.owner.profile
            previous = state.get('revision', EMPTY_REVISION)
            ancestor = common_revision(folder, previous, revision, password)
            prepared, conflicts = merge_notes(profile.data, imported, ancestor)
            if conflicts:
                visible_names = '\n'.join(conflicts[:16])
                if len(conflicts) > 16:
                    visible_names += f'\n… and {len(conflicts)-16} more'
                title = f'Review sync · {len(conflicts)} separate note copies'
                review = {'note_conflicts':visible_names, **imported}
            else:
                title, review = 'Review synced workspace', imported
            if not backup.review(title, review):
                return
            reviewed = set(state.get('reviewed', [])) | {previous, revision}
            visible = {identity for identity, _ in heads}
            marker = {'folder':folder, 'revision':revision, 'reviewed':sorted(reviewed & visible)}
            if fingerprint(prepared) == fingerprint(imported):
                marker['local_digest'] = fingerprint(prepared)
            prepared['study_sync'] = marker
            profile.timer.stop()
            profile.file.save(prepared)
            backup.activate(prepared)
            summary = (f'Synced. Both versions are present for {len(conflicts):,} note conflicts.'
                       if conflicts else 'Synced study work. This device’s provider and system settings were kept.')
            self.status_text(summary)
            self.render_sync()
            self.refresh()
        except (OSError,ValueError,RuntimeError,ProfileError) as error:
            self.status_text(error)
        finally:
            if backup:
                backup.deleteLater()
