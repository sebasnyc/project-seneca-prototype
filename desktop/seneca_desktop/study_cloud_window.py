"""Desktop editing for the signed-in account's opt-in shared study library."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout)

from .study_sync import content


class CloudStudyWindow(QDialog):
    def __init__(self, window, account):
        super().__init__(window)
        self.window = window
        self.account = account
        self.owner_id = account.owner
        self.current = None
        self.setWindowTitle('Seneca · Cloud Study')
        self.resize(710, 600)
        layout = QVBoxLayout(self)
        self.status = QLabel('Saved changes sync when you’re online.')
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.account.study_status.connect(self.status.setText)
        self.account.study_owner_changed.connect(self.reject)
        self.account.study_updated.connect(self.reload_list)
        tools = QHBoxLayout()
        for label, action in [('New item', self.new), ('Copy from this device', self.copy_local),
                              ('Refresh', self.refresh)]:
            self.button(tools, label, action)
        layout.addLayout(tools)
        self.items = QListWidget()
        self.items.setAccessibleName('Cloud study items')
        self.items.itemActivated.connect(lambda item: self.load(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.items, 1)
        form = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItem('Markdown note', 'note')
        self.kind.addItem('Assignment', 'task')
        self.kind.currentIndexChanged.connect(self.kind_changed)
        self.title = QLineEdit()
        self.title.setMaxLength(120)
        self.body = QPlainTextEdit()
        self.due = QLineEdit()
        self.due.setPlaceholderText('YYYY-MM-DD')
        self.completed_box = QCheckBox('Completed')
        for label, widget in [('Type', self.kind), ('Title', self.title), ('Text', self.body),
                              ('Due date', self.due), ('', self.completed_box)]:
            form.addRow(label, widget)
        layout.addLayout(form)
        actions = QHBoxLayout()
        self.button(actions, 'Save', self.save)
        self.remove = self.button(actions, 'Delete cloud item', self.delete)
        self.button(actions, 'Close', self.accept)
        layout.addLayout(actions)
        self.new()
        self.refresh()

    @staticmethod
    def button(layout, label, action):
        button = QPushButton(label)
        button.clicked.connect(action)
        layout.addWidget(button)
        return button

    def kind_changed(self):
        task = self.kind.currentData() == 'task'
        self.due.setEnabled(task)
        self.completed_box.setEnabled(task)

    def refresh(self):
        self.account.sync()
        self.reload_list()

    def reload_list(self):
        try:
            rows = sorted(self.account.study.records(self.owner_id),
                          key=lambda row: row['data']['title'].casefold())
        except Exception:
            self.status.setText('Could not open the study cache on this device.')
            return
        selected_id = self.current['id'] if self.current else None
        self.items.clear()
        for row in rows:
            title = row['data']['title']
            if row.get('conflict_of'):
                title += ' · Conflict copy'
            if row.get('pending'):
                title += ' · Waiting to sync'
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.items.addItem(item)
            if row['id'] == selected_id:
                self.items.setCurrentItem(item)

    def load(self, row):
        self.current = row
        values = row['data'] if row else {}
        self.kind.setEnabled(row is None)
        self.remove.setEnabled(row is not None)
        self.kind.setCurrentIndex(self.kind.findData(row['kind']) if row else 0)
        self.title.setText(values.get('title', ''))
        self.body.setPlainText(values.get('body', ''))
        self.due.setText(values.get('due', ''))
        self.completed_box.setChecked(values.get('done', False))
        self.kind_changed()

    def new(self):
        self.load(None)

    def save(self):
        kind = self.kind.currentData()
        before = self.current or {}
        try:
            value = content(kind, self.title.text(), self.body.toPlainText(),
                            self.completed_box.isChecked(), self.due.text().strip())
            self.write(before, kind, value)
        except ValueError as error:
            self.status.setText(str(error))
            return
        except Exception:
            self.status.setText('Could not save this item on the device.')
            return
        self.new()
        self.refresh()
        self.status.setText('Saved on this device. Waiting to sync.')

    def write(self, before, kind, value, delete=False):
        if self.account.owner != self.owner_id:
            raise ValueError('Your Seneca account changed.')
        return self.account.study.enqueue(self.owner_id, before.get('id'), before.get('version', 0),
                                          kind, value, delete)

    def delete(self):
        if not self.current:
            return
        answer = QMessageBox.question(self, 'Delete cloud item?',
                                      'Remove this item from Cloud Study on all signed-in devices?')
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.write(self.current, self.current['kind'], {}, True)
        except Exception:
            self.status.setText('Could not save the deletion on this device.')
            return
        self.new()
        self.refresh()

    def copy_local(self):
        data = self.window.workspace().data
        notes = [('note', n.get('title', ''), n.get('body', ''), False, '')
                 for n in data.get('brain_notes', [])]
        tasks = [('task', t.get('name', ''), '', t.get('done', False), (t.get('due') or '')[:10])
                 for t in data.get('tasks', []) if not t.get('deadline_cancelled')]
        choices = notes + tasks
        if not choices:
            self.status.setText('There are no local notes or assignments to copy.')
            return
        labels = [f'{index + 1}. {"Note" if row[0] == "note" else "Assignment"} · {row[1]}'
                  for index, row in enumerate(choices)]
        label, ok = QInputDialog.getItem(self, 'Copy local study item',
                                        'Choose one item to copy to your Seneca account.', labels, 0, False)
        if not ok:
            return
        kind, title, body, done, due = choices[labels.index(label)]
        self.load(None)
        self.kind.setCurrentIndex(self.kind.findData(kind))
        self.title.setText(title[:120])
        self.body.setPlainText(body)
        self.due.setText(due)
        self.completed_box.setChecked(done)
        self.status.setText('Review this copy and click Save to sync it. Attachments stay in the original note.')
