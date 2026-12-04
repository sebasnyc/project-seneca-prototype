"""A local school day: timetable, quick capture, assignment views and reviewed replanning."""
from .ui import tokens

from datetime import datetime,time,timedelta
from PySide6.QtCore import Qt,QDate,QDateTime,QTime,QMimeData,QTimer
from PySide6.QtGui import QColor,QDrag,QPainter,QPen
from PySide6.QtWidgets import (QToolButton,QMenu,QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QPushButton,QComboBox,QSpinBox,QTabWidget,QWidget,QListWidget,QListWidgetItem,QTreeWidget,QTreeWidgetItem,QCalendarWidget,QStackedWidget,QPlainTextEdit,QLineEdit,QDateTimeEdit,QDateEdit,QTimeEdit,QDialogButtonBox,QCheckBox,QMessageBox,QFileDialog,QInputDialog,QScrollArea,QLayout,QAbstractItemView,QHeaderView,QTableWidget,QTableWidgetItem)
from .ui.components import Toast, panel_layout
from .theme import role
from .school_core import import_ics,meetings,catch_up_plan,apply_plan,aware,schedule_study_block
from .brain_core import new_note,stamp
from .workspace_core import key,text
from .strings import OPEN_SLOT
from .meeting_form import MeetingForm


class TimetableGrid(QTableWidget):
    first_hour = 8
    today = None

    def paintEvent(self, event):
        super().paintEvent(event)
        now = datetime.now().astimezone()
        row = now.hour - self.first_hour
        if self.today is None or now.date() != self.today or not 0 <= row < self.rowCount():
            return
        rect = self.visualRect(self.model().index(row, now.weekday()))
        y = rect.top() + round(rect.height() * now.minute / 60)
        painter = QPainter(self.viewport())
        painter.setPen(QPen(QColor(tokens.TEAL), 2))
        painter.drawLine(rect.left(), y, rect.right(), y)
        painter.end()

class CalendarPage(QWidget):
    def __init__(self, owner, *, embedded=True):
        super().__init__();self.owner=owner;self.embedded=embedded;self.loading=False;self.active_assignment=None
        layout=panel_layout(self)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1);self.build_timetable();self.build_capture();self.build_assignments();self.build_plan()
        self.assignment_page = self.tabs.widget(2)
        self.tabs.setTabVisible(1, False)
        self.tabs.setTabVisible(3, False)
        self.status=Toast('');self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.status);self.status.setVisible(False)
        self.refresh()
        for label in self.findChildren(QLabel):label.setWordWrap(True)
        for editor in self.findChildren(QTimeEdit):editor.setDisplayFormat('HH:mm')
    @property
    def data(self):return self.owner.workspace().data
    def page(self,title):
        w=QWidget();w.setObjectName('settingsContent');layout=QVBoxLayout(w);layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize);scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(w);self.tabs.addTab(scroll,title);return layout
    def button(self,row,name,fn):b=QPushButton(name);b.clicked.connect(fn);row.addWidget(b);return b
    def subjects(self,combo,selected=None):
        combo.clear();combo.addItem('Unfiled',None)
        for s in self.data['subjects']:combo.addItem(s['name'],s['id'])
        combo.setCurrentIndex(max(0,combo.findData(selected)))
    def build_timetable(self):
        layout=self.page('Week')
        self.week_offset=0
        week_bar=QHBoxLayout()
        self.button(week_bar,'‹ Previous week',lambda:self.move_week(-1))
        self.week_title=role(QLabel(),'cardTitle')
        self.week_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        week_bar.addWidget(self.week_title,1)
        self.button(week_bar,'This week',lambda:self.move_week(0))
        self.button(week_bar,'Next week ›',lambda:self.move_week(1))
        actions = QToolButton()
        actions.setText('Schedule')
        actions.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(actions)
        menu.addAction('Add weekly class…', self.add_class)
        menu.addAction('Import calendar (.ics)…', self.import_calendar)
        menu.addAction('Import syllabus…', self.owner.open_syllabus)
        menu.addSeparator()
        menu.addAction('Suggest study blocks', self.suggest_blocks)
        actions.setMenu(menu)
        week_bar.addWidget(actions)
        layout.addLayout(week_bar)
        body=QHBoxLayout()
        self.week_table=TimetableGrid(0,7)
        self.week_table.setAccessibleName('Weekly class and focus timetable')
        self.week_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.week_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.week_table.horizontalHeader().setMinimumSectionSize(60)
        self.week_table.setMinimumHeight(320 if self.embedded else 290)
        self.week_table.verticalHeader().setMinimumSectionSize(23)
        self.week_table.setWordWrap(False)
        slot_signal = self.week_table.cellClicked if self.embedded else self.week_table.cellDoubleClicked
        slot_signal.connect(self.add_at_slot)
        self.week_clock=QTimer(self)
        self.week_clock.setInterval(30_000)
        self.week_clock.timeout.connect(self.refresh_week_clock)
        self.week_clock.start()
        body.addWidget(self.week_table,1)
        self.proposed_plan = None
        layout.addLayout(body,1)
        if self.embedded:
            layout.addWidget(role(QLabel('Assignments this week'),'section'))
            self.week_assignments=QListWidget()
            self.week_assignments.setMaximumHeight(88)
            self.week_assignments.itemDoubleClicked.connect(self.edit_week_assignment)
            layout.addWidget(self.week_assignments)
            from .ui.components import EmptyState
            from .strings import NO_ASSIGNMENTS_WEEK
            self.week_empty = EmptyState(NO_ASSIGNMENTS_WEEK, None)
            layout.addWidget(self.week_empty)
        controls = QHBoxLayout()
        controls.addStretch()
        self.accept_blocks = self.button(controls, 'Accept blocks', self.accept_suggestion)
        self.dismiss_blocks = self.button(controls, 'Dismiss', self.dismiss_suggestion)
        self.accept_blocks.hide()
        self.dismiss_blocks.hide()
        layout.addLayout(controls)
        self.meeting_selection = None

    def move_week(self,step):
        self.week_offset=max(-52,min(52,self.week_offset+step)) if step else 0
        self.refresh()

    def edit_week_assignment(self, item):
        identity=item.data(Qt.ItemDataRole.UserRole)
        if identity:self.edit_task(existing=True, identity=identity)

    def week_start(self, now):
        first=now.date()-timedelta(days=now.weekday())+timedelta(weeks=self.week_offset)
        return datetime.combine(first,time.min).astimezone()

    def refresh_week_clock(self):
        if self.isVisible():
            now=datetime.now().astimezone()
            if not self.week_offset and (self.week_table.today!=now.date() or not 0<=now.hour-self.week_table.first_hour<self.week_table.rowCount()):
                self.refresh_week(now)
            else:
                self.week_table.viewport().update()

    def refresh_week(self,now):
        start=self.week_start(now)
        dates=[start.date()+timedelta(days=i) for i in range(7)]
        end=datetime.combine(start.date()+timedelta(days=7),time.min).astimezone()
        self.week_title.setText(f'{dates[0]:%b %d} – {dates[-1]:%b %d, %Y}')
        blocks=[b for b in self.data.get('school_blocks',[]) if not b.get('done')]
        slots={}
        rows=[(m['name'],m['start'],m['end'],False) for m in meetings(self.data,start,end)]
        rows.extend((b['name'],aware(b['start']),aware(b['end']),True) for b in blocks if start<=aware(b['start'])<end)
        for name,begins,ends,focus in sorted(rows,key=lambda row:row[1]):
            local_start,local_end=begins.astimezone(),ends.astimezone()
            visible_start=max(local_start,start)
            slot=visible_start.replace(minute=0,second=0,microsecond=0,tzinfo=None)
            until=min(local_end,end).replace(tzinfo=None)
            first_slot=True
            while slot<until:
                day=(slot.date()-start.date()).days
                slots.setdefault((slot.hour,day),[]).append((name,local_start,local_end,focus,first_slot))
                slot+=timedelta(hours=1)
                first_slot=False
        for block in (self.proposed_plan or {}).get('blocks', []):
            proposed = aware(block['start']).astimezone()
            day = (proposed.date()-dates[0]).days
            if 0 <= day <= 6:
                slots.setdefault((proposed.hour, day), []).append(
                    ('Suggested · '+block['name'], proposed, aware(block['end']).astimezone(), True, True))
        today_hours=[now.hour] if now.date() in dates else []
        hours=[hour for hour,_ in slots]+today_hours
        self.week_open_hour = min(8, min((hour for hour, _ in slots), default=9)-1)
        self.week_open_hour = max(0, self.week_open_hour)
        first=min([self.week_open_hour,*hours])
        last=max([17,*hours])
        self.week_table.clearContents()
        self.week_table.setRowCount(last-first+1)
        self.week_table.setHorizontalHeaderLabels([f'{d:%a %d}' for d in dates])
        self.week_table.setVerticalHeaderLabels([f'{hour:02d}:00' for hour in range(first,last+1)])
        self.week_table.first_hour=first
        self.week_table.today=now.date() if now.date() in dates else None
        if self.week_table.today:
            column=dates.index(now.date())
            header=self.week_table.horizontalHeaderItem(column)
            header.setText(f'Today · {now.day}')
            header.setToolTip(f'{now:%A, %B %d}')
            for row in range(self.week_table.rowCount()):
                item=QTableWidgetItem()
                item.setBackground(QColor(tokens.GOLD_WASH))
                self.week_table.setItem(row,column,item)
        for (hour,day),items in slots.items():
            lines=[f'{begins:%H:%M}–{ends:%H:%M}\n{"Focus · " if focus else ""}{name}' if first_slot else f'↳ {name}'
                   for name,begins,ends,focus,first_slot in items]
            cell=QTableWidgetItem('\n\n'.join(lines))
            cell.setToolTip(cell.text())
            cell.setBackground(QColor(tokens.TEAL_WASH if all(item[3] for item in items) else tokens.GOLD_WASH))
            cell.setForeground(QColor(tokens.INK))
            self.week_table.setItem(hour-first,day,cell)
        self.week_table.resizeRowsToContents()
        if self.embedded:
            self.week_assignments.clear()
            for task in sorted(self.data['tasks'],key=lambda task:aware(task['due'])):
                due=aware(task['due']).astimezone()
                if start<=due<end and not task.get('deadline_cancelled'):
                    item=QListWidgetItem(f"{due:%a %H:%M} · {task['name']}" + (' · Done' if task['done'] else ''))
                    item.setData(Qt.ItemDataRole.UserRole, task['id'])
                    self.week_assignments.addItem(item)
            self.week_assignments.setVisible(bool(self.week_assignments.count()))
            self.week_empty.setVisible(not self.week_assignments.count())
    def add_at_slot(self, row, column):
        item = self.week_table.item(row, column)
        now = datetime.now().astimezone()
        day = self.week_start(now).date() + timedelta(days=column)
        slot = datetime.combine(day, time(self.week_table.first_hour + row))
        if item and item.text():
            self.meeting_menu(row, column, slot)
            return
        choice, confirmed = QInputDialog.getItem(self, OPEN_SLOT, f'{slot:%A, %b %d · %H:%M}',
                                                 ['Class', 'Study block', 'Assignment'], 0, False)
        if confirmed and choice == 'Class':
            self.add_class(slot=slot)
        elif confirmed and choice == 'Study block':
            self.add_study_block(slot)
        elif confirmed and choice == 'Assignment':
            self.edit_task(slot=slot)

    def meeting_menu(self, row, column, slot):
        start, end = slot.astimezone(), (slot + timedelta(hours=1)).astimezone()
        menu = QMenu(self)
        for series in self.data.get('school_classes', []):
            for index, meeting in enumerate(series['meetings']):
                begins, ends = aware(meeting['start']), aware(meeting['end'])
                if begins >= end or ends <= start:
                    continue
                entry = menu.addMenu(f"{begins.astimezone():%H:%M} · {series['name']}")
                for title, action in (('Edit this meeting…', self.edit_meeting),
                                      ('Change linked class…', self.link_class),
                                      ('Remove series…', self.remove_class)):
                    entry.addAction(title, lambda _checked=False, action=action, identity=series['id'], index=index:
                                    self.run_meeting_action(action, identity, index))
        if not menu.isEmpty():
            corner = self.week_table.visualRect(self.week_table.model().index(row, column)).bottomLeft()
            menu.exec(self.week_table.viewport().mapToGlobal(corner))
        menu.deleteLater()

    def run_meeting_action(self, action, identity, index):
        self.meeting_selection = (identity, index)
        try:
            action()
        finally:
            self.meeting_selection = None

    def add_study_block(self, slot):
        assignments = [task for task in self.data['tasks'] if not task.get('done') and not task.get('deadline_cancelled')]
        if not assignments:
            self.tabs.setCurrentIndex(2)
            self.status.setText('Add an assignment before scheduling a study block.')
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('Add study block')
        form = QFormLayout(dialog)
        assignment = QComboBox()
        for task in assignments:
            assignment.addItem(f'{task["name"]} · due {aware(task["due"]).astimezone():%b %d}', task['id'])
        minutes = QSpinBox()
        minutes.setRange(1, min(120, (24-slot.hour)*60))
        minutes.setValue(25)
        form.addRow('Starts', QLabel(f'{slot:%A, %b %d · %H:%M}'))
        form.addRow('Assignment', assignment)
        form.addRow('Minutes', minutes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            schedule_study_block(self.data, assignment.currentData(), slot.astimezone(), minutes.value())
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.owner.save_workspace()
        self.refresh()
        self.status.setText('Study block added to your timetable.')

    def add_class(self, *_, slot=None):
        options = [(course['name'], course['id']) for course in self.data['subjects']]
        if not options:
            self.status.setText('Add a class in Classes before scheduling it.')
            return
        form = MeetingForm(self, options, slot=slot)
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        series = self.data.setdefault('school_classes', [])
        if len(series) >= 200 or sum(len(row['meetings']) for row in [*series, form.series]) > 3000:
            self.status.setText('Timetable supports 200 series and 3,000 meetings.')
            return
        series.append(form.series)
        self.owner.save_workspace()
        self.refresh()
        self.owner.refresh_class_quiet()
        self.status.setText(f"{form.series['name']} added to your timetable.")

    def import_calendar(self):
        path,_=QFileDialog.getOpenFileName(self,'Choose calendar export','','Calendar (*.ics)')
        if not path:return
        from .exchange_files import read_selected
        try:
            rows,warnings=import_ics(read_selected(path,{'.ics'}));known={c.get('import_key') for c in self.data.get('school_classes',[])};rows=[r for r in rows if r['import_key'] not in known]
            if len(self.data.get('school_classes',[]))+len(rows)>200 or sum(len(c['meetings']) for c in self.data.get('school_classes',[])+rows)>3000:raise ValueError('Timetable exceeds 200 series or 3,000 meetings.')
            d=QDialog(self);d.setWindowTitle('Review calendar import · next 16 weeks');d.resize(750,650);layout=QVBoxLayout(d);preview=QPlainTextEdit();preview.setReadOnly(True)
            preview.setPlainText('Nothing is imported until Save. Unsupported events below are excluded; review them and add missing classes manually.\n\n'+'\n'.join(warnings)+'\n\n'+'\n\n'.join(c['name']+'\n'+'\n'.join(m['start']+' → '+m['end'] for m in c['meetings']) for c in rows));layout.addWidget(preview)
            buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);buttons.button(QDialogButtonBox.StandardButton.Save).setEnabled(bool(rows));layout.addWidget(buttons)
            if d.exec()==QDialog.DialogCode.Accepted:self.data.setdefault('school_classes',[]).extend(rows);self.owner.save_workspace();self.refresh();self.owner.refresh_class_quiet();self.status.setText(f'Imported {len(rows)} class series locally. Review course associations and unsupported events.')
        except (OSError,ValueError) as e:self.status.setText(str(e))
    def selected_class(self):
        value = self.meeting_selection
        return next((c for c in self.data.get('school_classes',[]) if value and c['id']==value[0]),None),value[1] if value else None
    def link_class(self):
        c,_=self.selected_class()
        if not c:return
        d=QDialog(self);d.setWindowTitle('Class course association');form=QFormLayout(d);name=QLineEdit(c['name']);course=QComboBox();self.subjects(course,c.get('subject'));form.addRow('Name',name);form.addRow('Course',course);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);form.addRow(buttons)
        if d.exec()==QDialog.DialogCode.Accepted:
            try:c.update(name=text(name.text(),120),subject=course.currentData(),topic=None);self.owner.save_workspace();self.refresh()
            except ValueError as e:self.status.setText(str(e))
    def edit_meeting(self):
        c,index=self.selected_class()
        if c is None:return
        m=c['meetings'][index];d=QDialog(self);d.setWindowTitle('Edit this dated meeting');form=QFormLayout(d);a=QDateTimeEdit(QDateTime(aware(m['start']).astimezone()));b=QDateTimeEdit(QDateTime(aware(m['end']).astimezone()));a.setCalendarPopup(True);b.setCalendarPopup(True);form.addRow('Starts · device time',a);form.addRow('Ends · device time',b);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);form.addRow(buttons)
        if d.exec()==QDialog.DialogCode.Accepted:
            start=a.dateTime().toPython().astimezone();end=b.dateTime().toPython().astimezone()
            if not timedelta(minutes=1)<=end-start<=timedelta(hours=12):self.status.setText('Meeting duration must be 1 minute to 12 hours.');return
            m.update(start=start.isoformat(),end=end.isoformat());self.owner.save_workspace();self.refresh();self.owner.refresh_class_quiet()
    def remove_class(self):
        c,_=self.selected_class()
        if c and QMessageBox.question(self,'Remove class series?',c['name']+' · remove all of its dated meetings? Notes and captures stay.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)==QMessageBox.StandardButton.Yes:self.data['school_classes']=[v for v in self.data['school_classes'] if v['id']!=c['id']];self.owner.save_workspace();self.refresh();self.owner.refresh_class_quiet()
    def capture_class(self):
        c,_=self.selected_class()
        if c:self.capture_course.setCurrentIndex(max(0,self.capture_course.findData(c.get('subject'))));self.tabs.setCurrentIndex(1)
    def build_capture(self):
        layout=self.page('After class');layout.addWidget(QLabel('A one-minute check-in. Save your own words as a connected note; no AI request is made.'))
        self.capture_course=QComboBox();layout.addWidget(self.capture_course);self.clicked=QPlainTextEdit();self.unclear=QPlainTextEdit();self.next=QPlainTextEdit()
        for editor,label in [(self.clicked,'What clicked today?'),(self.unclear,'What is still confusing?'),(self.next,'What is my next question or step?')]:editor.setPlaceholderText(label);layout.addWidget(editor,1);editor.textChanged.connect(self.save_capture_draft)
        self.capture_course.currentIndexChanged.connect(self.save_capture_draft);self.button(layout,'Save check-in to my second brain',self.save_capture)
    def save_capture_draft(self,*_):
        if self.loading:return
        values={k:w.toPlainText() for k,w in [('clicked',self.clicked),('unclear',self.unclear),('next',self.next)]}
        if any(len(v)>4000 for v in values.values()):
            self.loading=True
            for editor in (self.clicked,self.unclear,self.next):
                if len(editor.toPlainText())>4000:editor.undo()
            self.loading=False;self.status.setText('Input beyond the 4,000-character field limit was not added.');return
        self.data['school_capture_draft']={'subject':self.capture_course.currentData(),'topic':None,**values};self.owner.save_workspace()
    def save_capture(self):
        values={k:w.toPlainText() for k,w in [('clicked',self.clicked),('unclear',self.unclear),('next',self.next)]}
        if not any(v.strip() for v in values.values()) or any(len(v)>4000 for v in values.values()):self.status.setText('Add a check-in, with up to 4,000 characters per field.');return
        if len(self.data.get('school_captures',[]))>=2000:self.status.setText('The check-in collection reached its limit. Export a backup before starting another collection.');return
        subject=self.capture_course.currentData();name=self.owner.workspace().subject(subject)['name'] if subject else 'After class';title=name+' · '+datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S');body='What clicked\n'+values['clicked']+'\n\nStill confusing\n'+values['unclear']+'\n\nNext question / step\n'+values['next']
        try:n=new_note(self.data,title[:120],body,subject,origin='capture')
        except ValueError as e:self.status.setText(str(e));return
        self.data.setdefault('school_captures',[]).append({'id':key(),'note':n['id'],'title':title[:160],'when':stamp(),'subject':subject,'topic':None,**values});self.loading=True
        for editor in (self.clicked,self.unclear,self.next):editor.clear()
        self.loading=False;self.data.pop('school_capture_draft',None);self.owner.save_workspace();self.status.setText('Check-in saved as your own dated note. You can link it or ask the tutor later.');self.refresh()
    def build_assignments(self):
        layout=self.page('Assignments');self.mode=QComboBox();self.mode.addItems(['Checklist','Board','Calendar']);layout.addWidget(self.mode);self.views=QStackedWidget();layout.addWidget(self.views,1);self.mode.currentIndexChanged.connect(self.views.setCurrentIndex)
        self.tasks=QTreeWidget();self.tasks.setHeaderLabels(['Assignment','Due','Minutes']);self.tasks.itemChanged.connect(self.task_checked);self.views.addWidget(self.tasks)
        board=QWidget();columns=QHBoxLayout(board);self.columns=[];window=self
        class Column(QListWidget):
            def startDrag(column,actions):
                item=column.currentItem()
                if item is None:return
                drag=QDrag(column);mime=QMimeData();mime.setData('application/x-seneca-assignment',item.data(Qt.ItemDataRole.UserRole).encode());drag.setMimeData(mime);drag.exec(Qt.DropAction.MoveAction)
            def dragEnterEvent(column,event):
                if event.mimeData().hasFormat('application/x-seneca-assignment'):event.acceptProposedAction()
            def dragMoveEvent(column,event):column.dragEnterEvent(event)
            def dropEvent(column,event):
                try:identity=bytes(event.mimeData().data('application/x-seneca-assignment')).decode('ascii')
                except UnicodeError:return
                if any(t['id']==identity for t in window.data['tasks']):window.set_stage(identity,column.stage);event.acceptProposedAction()
        for stage in ('To do','Working','Done'):
            container=QWidget();v=QVBoxLayout(container);v.addWidget(QLabel(stage));col=Column();col.stage=stage;col.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop);col.setDragEnabled(True);col.setAcceptDrops(True);col.setDropIndicatorShown(True);v.addWidget(col);columns.addWidget(container);self.columns.append(col);col.itemPressed.connect(lambda item,col=col:self.choose_assignment(item,col))
        self.views.addWidget(board)
        calendar=QWidget();v=QVBoxLayout(calendar);self.calendar=QCalendarWidget();self.calendar.selectionChanged.connect(self.calendar_day);v.addWidget(self.calendar);self.due=QListWidget();v.addWidget(self.due);self.views.addWidget(calendar)
        row=QHBoxLayout();self.button(row,'Add assignment',self.edit_task);self.button(row,'Edit selected',lambda:self.edit_task(existing=True));self.stage=QComboBox();self.stage.addItems(['To do','Working','Done']);row.addWidget(self.stage);self.button(row,'Set selected stage',self.change_stage);layout.addLayout(row)
    def selected_task(self):
        if self.mode.currentIndex()==0:item=self.tasks.currentItem();return item.data(0,Qt.ItemDataRole.UserRole) if item else None
        if self.mode.currentIndex()==2:item=self.due.currentItem();return item.data(Qt.ItemDataRole.UserRole) if item else None
        selected=[item.data(Qt.ItemDataRole.UserRole) for col in self.columns for item in col.selectedItems()]
        return self.active_assignment if self.active_assignment in selected else selected[0] if selected else None
    def choose_assignment(self,item,column):
        self.active_assignment=item.data(Qt.ItemDataRole.UserRole)
        for other in self.columns:
            if other is not column:other.clearSelection()
    def edit_task(self,*_,existing=False,identity=None,subject=None,topic=None,parent=None,slot=None):
        selected = identity or self.selected_task()
        old=next((t for t in self.data['tasks'] if t['id']==selected),None) if existing else None
        if existing and old is None:self.status.setText('Select an assignment first.');return
        d=QDialog(parent or self);d.setWindowTitle('Edit assignment' if old else 'Add assignment');f=QFormLayout(d);name=QLineEdit(old['name'] if old else '');due=QDateTimeEdit(QDateTime(aware(old['due']).astimezone()) if old else (QDateTime(slot) if slot is not None else QDateTime.currentDateTime().addDays(1)));due.setCalendarPopup(True);minutes=QSpinBox();minutes.setRange(0,600);minutes.setValue(old['minutes'] if old else 60);course=QComboBox();self.subjects(course,old.get('subject') if old else subject)
        for label,w in [('Assignment',name),('Due · device time',due),('Remaining minutes',minutes),('Course',course)]:f.addRow(label,w)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);f.addRow(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        try:
            value=text(name.text(),160);when=due.dateTime().toPython().astimezone().isoformat()
            if old:
                if old.get('subject')!=course.currentData():old['topic']=None
                old.update(name=value,due=when,minutes=minutes.value(),subject=course.currentData(),notified=False)
            else:self.owner.workspace().add_task(value,when,minutes.value(),course.currentData(),topic if course.currentData()==subject else None)
            self.owner.save_workspace();self.refresh()
        except ValueError as e:self.status.setText(str(e))
    def task_checked(self,item,*_):
        if not self.loading:self.set_stage(item.data(0,Qt.ItemDataRole.UserRole),'Done' if item.checkState(0)==Qt.CheckState.Checked else 'To do')
    def change_stage(self):
        identity=self.selected_task()
        if identity:self.set_stage(identity,self.stage.currentText())
    def set_stage(self,identity,stage):
        task=next((t for t in self.data['tasks'] if t['id']==identity),None)
        if not task:return
        task['stage']=stage;task['done']=stage=='Done'
        if task['done']:task.setdefault('completed_at',stamp())
        else:task.pop('completed_at',None)
        self.owner.save_workspace();self.refresh()
    def calendar_day(self):
        day=self.calendar.selectedDate().toString('yyyy-MM-dd');self.due.clear()
        for task in self.data['tasks']:
            if aware(task['due']).astimezone().date().isoformat()==day:item=QListWidgetItem(('Done · ' if task.get('done') else '')+task['name']+' · '+aware(task['due']).astimezone().strftime('%H:%M'));item.setData(Qt.ItemDataRole.UserRole,task['id']);self.due.addItem(item)
    def build_plan(self):
        layout=self.page('Catch-up plan');note=QLabel('Set realistic available hours. Plans avoid saved classes with a 10-minute buffer, include short breaks and keep every deadline intact. Overdue work is labeled late; time that cannot fit is reported. Preview replaces unfinished blocks only after approval.');note.setWordWrap(True);layout.addWidget(note)
        pref=self.data.get('school_preferences',{});row=QHBoxLayout();self.available_from=QTimeEdit(QTime.fromString(pref.get('available_from','16:00'),'HH:mm'));self.available_until=QTimeEdit(QTime.fromString(pref.get('available_until','21:00'),'HH:mm'));row.addWidget(QLabel('Available from'));row.addWidget(self.available_from);row.addWidget(QLabel('until'));row.addWidget(self.available_until);layout.addLayout(row)
        row=QHBoxLayout();self.daily=QSpinBox();self.daily.setRange(5,480);self.daily.setValue(pref.get('daily_minutes',90));self.daily.setSuffix(' min/day');row.addWidget(self.daily);self.days=QSpinBox();self.days.setRange(1,14);self.days.setValue(7);self.days.setSuffix(' days');row.addWidget(self.days);self.button(row,'Preview catch-up plan',self.preview_plan);layout.addLayout(row)
        for w in (self.available_from,self.available_until):w.timeChanged.connect(self.save_preferences)
        self.daily.valueChanged.connect(self.save_preferences);self.blocks=QListWidget();layout.addWidget(self.blocks,1);row=QHBoxLayout();self.button(row,'Start selected study block',self.start_block);self.button(row,'Mark selected block finished',self.finish_block);layout.addLayout(row)
    def save_preferences(self,*_):
        if self.loading or not hasattr(self,'available_from'):return
        a=self.available_from.time().toString('HH:mm');b=self.available_until.time().toString('HH:mm')
        if a>=b:self.status.setText('Available time must end after it starts. The previous settings were kept.');return
        self.data['school_preferences']={'available_from':a,'available_until':b,'daily_minutes':self.daily.value(),'quiet_during_class':self.data.get('school_preferences',{}).get('quiet_during_class',True)};self.owner.save_workspace();self.owner.refresh_class_quiet()
    def suggest_blocks(self):
        if self.owner.focused:
            self.status.setText('Finish or pause the current study block first.')
            return
        preferences = self.data.get('school_preferences', {})
        self.proposed_plan = catch_up_plan(self.data, days=7, daily_minutes=preferences.get('daily_minutes', 90))
        if not self.proposed_plan['blocks']:
            self.status.setText('No study blocks fit the current assignments and availability.')
            self.proposed_plan = None
        self.accept_blocks.setVisible(self.proposed_plan is not None)
        self.dismiss_blocks.setVisible(self.proposed_plan is not None)
        self.refresh()

    def accept_suggestion(self):
        if not self.proposed_plan or self.owner.focused:
            return
        try:
            apply_plan(self.data, self.proposed_plan)
        except ValueError as error:
            self.status.setText(str(error))
        else:
            self.owner.save_workspace()
            self.status.setText('Study blocks saved.')
        self.dismiss_suggestion()

    def dismiss_suggestion(self):
        self.proposed_plan = None
        self.accept_blocks.hide()
        self.dismiss_blocks.hide()
        self.refresh()

    def preview_plan(self):
        if self.owner.study and self.owner.study.focus.clock.started is not None:self.status.setText('Pause or finish the active focus session before rebuilding its plan.');return
        self.save_preferences()
        try:plan=catch_up_plan(self.data,days=self.days.value(),daily_minutes=self.daily.value())
        except ValueError as e:self.status.setText(str(e));return
        d=QDialog(self);d.setWindowTitle('Review realistic catch-up plan');d.resize(750,650);layout=QVBoxLayout(d);view=QPlainTextEdit();view.setReadOnly(True);view.setPlainText('Assignment deadlines remain unchanged. Unfinished old blocks are replaced only on Save. Any paused assigned focus block is reset on approval.\n\n'+'\n'.join(('LATE · ' if b['late'] else '')+b['start']+' · '+b['name']+f' · {b["minutes"]} min' for b in plan['blocks'])+'\n\nCould not fit:\n'+'\n'.join(f'{v["name"]}: {v["minutes"]} min · {v["reason"]}' for v in plan['unplaced']));layout.addWidget(view);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);layout.addWidget(buttons)
        if d.exec()==QDialog.DialogCode.Accepted:
            try:
                apply_plan(self.data,plan)
                if self.owner.focus_task and self.owner.study:self.owner.focus_task=None;self.owner.study.focus.reset_clock()
                self.owner.save_workspace();self.refresh();self.status.setText('Approved study blocks saved. Deadlines and completed blocks stayed unchanged.')
            except ValueError as e:self.status.setText(str(e))
    def selected_block(self):
        item=self.blocks.currentItem();return next((b for b in self.data.get('school_blocks',[]) if item and b['id']==item.data(Qt.ItemDataRole.UserRole)),None)
    def start_block(self, *_, identity=None):
        b=next((block for block in self.data.get('school_blocks',[]) if block['id']==identity),None) if identity else self.selected_block()
        study=self.owner.ensure_study()
        if not b or b.get('done'):return
        if study.conversation.pending or study.focus.clock.started is not None:self.status.setText('Finish or pause the current session first.');return
        task=next((t for t in self.data['tasks'] if t['id']==b['task']),None)
        if task is None or task.get('done') or b['minutes']>task['minutes'] or b.get('deadline',task['due'])!=task['due']:self.status.setText('This assignment changed. Preview a new plan.');return
        study.focus.minutes.setValue(b['minutes']);study.focus.reset_clock();study.focus.toggle();self.owner.focus_task={**b,'id':key(),'school_block':b['id']};task['stage']='Working';self.owner.save_workspace();self.owner.open_quick_chat()
    def finish_block(self):
        b=self.selected_block()
        if not b or b.get('done'):return
        if self.owner.focus_task and self.owner.focus_task.get('school_block')==b['id']:self.status.setText('Finish or reset this block’s active timer first.');return
        if QMessageBox.question(self,'Record finished study block?','Record your reported completion and reduce estimated remaining work? This does not add measured focus minutes.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        b.update(done=True,completed_at=stamp());task=next((t for t in self.data['tasks'] if t['id']==b['task']),None)
        if task:task['minutes']=max(0,task['minutes']-b['minutes'])
        self.owner.save_workspace();self.refresh()
    def refresh(self,*_):
        self.loading=True;now=datetime.now().astimezone()
        self.refresh_week(now)
        draft=self.data.get('school_capture_draft',{});self.subjects(self.capture_course,draft.get('subject'));self.clicked.setPlainText(draft.get('clicked',''));self.unclear.setPlainText(draft.get('unclear',''));self.next.setPlainText(draft.get('next',''))
        self.tasks.clear()
        for c in self.columns:c.clear()
        for t in sorted(self.data['tasks'],key=lambda t:aware(t['due'])):
            item=QTreeWidgetItem([t['name'],aware(t['due']).astimezone().strftime('%b %d %H:%M'),str(t['minutes'])]);item.setData(0,Qt.ItemDataRole.UserRole,t['id']);item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable);item.setCheckState(0,Qt.CheckState.Checked if t.get('done') else Qt.CheckState.Unchecked);self.tasks.addTopLevelItem(item)
            stage='Done' if t.get('done') else t.get('stage','To do');index=2 if stage=='Done' else 1 if stage=='Working' else 0;line=QListWidgetItem(t['name']);line.setData(Qt.ItemDataRole.UserRole,t['id']);self.columns[index].addItem(line)
            if t['id']==self.active_assignment:self.columns[index].setCurrentItem(line)
        self.blocks.clear()
        for b in self.data.get('school_blocks',[]):
            item=QListWidgetItem(('Done · ' if b.get('done') else 'Missed · ' if aware(b['end'])<now else '')+aware(b['start']).astimezone().strftime('%a %b %d %H:%M')+' · '+b['name']+f' · {b["minutes"]} min');item.setData(Qt.ItemDataRole.UserRole,b['id']);self.blocks.addItem(item)
        from PySide6.QtGui import QTextCharFormat,QColor
        self.calendar.setDateTextFormat(QDate(),QTextCharFormat())
        for task in self.data['tasks']:
            day=aware(task['due']).astimezone().date();fmt=QTextCharFormat();fmt.setBackground(QColor(tokens.GOLD_WASH if not task.get('done') else tokens.WASH));fmt.setForeground(QColor(tokens.INK));self.calendar.setDateTextFormat(QDate(day.year,day.month,day.day),fmt)
        self.calendar_day();self.loading=False
    def showEvent(self,event):
        super().showEvent(event)
        self.refresh()
        QTimer.singleShot(0, self.scroll_to_class_hours)

    def scroll_to_class_hours(self):
        row = self.week_open_hour-self.week_table.first_hour
        index = self.week_table.model().index(row, 0)
        self.week_table.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtTop)
