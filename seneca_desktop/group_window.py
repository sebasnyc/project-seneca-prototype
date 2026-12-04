"""Explicit sharing and private practice in a study room."""
from dataclasses import replace
import threading

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtNetwork import QNetworkInterface
from PySide6.QtWidgets import (
    QComboBox, QDialog, QWidget, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QListWidget, QMessageBox, QSplitter, QVBoxLayout,
)

from .brain_core import new_note
from .group_core import Invite, Room, address, material, request
from .learning_window import button, editor, row_item, selection
from .theme import PanelHeader, role
from .workspace_core import key


class GroupWindow(QWidget):
    result = Signal(int, object, object)

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.room = self.remote = None
        self.epoch = 0
        self.pending = False
        self.state = {}
        self.imported = {}
        layout = QVBoxLayout(self)
        layout.addWidget(PanelHeader('Study workspace','Study room','Share selected material with classmates on the same local network.'))
        form = QFormLayout()
        self.alias = QLineEdit()
        self.alias.setMaxLength(40)
        self.alias.setText('Student')
        self.alias.setAccessibleName('Room display name')
        self.title = QLineEdit()
        self.title.setMaxLength(80)
        self.title.setText('Study together')
        self.interface = QComboBox()
        for item in QNetworkInterface.allAddresses():
            try:
                ip = address(item.toString())
            except ValueError:
                continue
            if not ip.startswith('127.'):
                self.interface.addItem(ip,ip)
        form.addRow('Display name',self.alias)
        form.addRow('Room name',self.title)
        form.addRow('Local network address',self.interface)
        layout.addLayout(form)
        row = QHBoxLayout()
        self.host_button = button(row,'Host…',self.host)
        self.join_button = button(row,'Join with invite…',self.join)
        self.invite_button = button(row,'Create invite…',self.invite)
        self.leave_button = button(row,'Leave / end room',self.leave)
        layout.addLayout(row)
        self.status = role(QLabel('No room connected.'),'status')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.members = QListWidget()
        self.members.setAccessibleName('Participants and unused invites')
        split.addWidget(self.members)
        self.materials = QListWidget()
        self.materials.setAccessibleName('Room materials')
        self.materials.currentRowChanged.connect(self.preview)
        split.addWidget(self.materials)
        self.content = editor('Selected shared material',read_only=True)
        split.addWidget(self.content)
        split.setSizes([110,240,400])
        layout.addWidget(split,2)
        row = QHBoxLayout()
        self.remove_button = button(row,'Remove selected guest',self.remove_guest)
        self.unshare_button = button(row,'Remove shared item',self.unshare)
        self.share_button = button(row,'Share a note or practice set…',self.share)
        self.keep_button = button(row,'Keep or practice privately…',self.keep)
        layout.addLayout(row)
        self.chat = editor('Room discussion',read_only=True)
        layout.addWidget(self.chat,1)
        row = QHBoxLayout()
        self.message = QLineEdit()
        self.message.setAccessibleName('Message to the room')
        self.message.setMaxLength(1000)
        self.message.setPlaceholderText('Message the room')
        self.message.returnPressed.connect(self.send_message)
        row.addWidget(self.message,1)
        self.chat_button = button(row,'Post',self.send_message)
        layout.addLayout(row)
        self.timer = QTimer(self)
        self.timer.setInterval(2200)
        self.timer.timeout.connect(self.poll)
        self.result.connect(self.receive)
        self.sync()

    def sync(self):
        connected = self.room is not None or self.remote is not None
        active = connected and not self.pending
        for control in (self.host_button,self.join_button):
            control.setEnabled(not connected and not self.pending)
        self.leave_button.setEnabled(connected or self.pending)
        for control in (self.share_button,self.keep_button,self.chat_button,self.message):
            control.setEnabled(active)
        for control in (self.invite_button,self.remove_button,self.unshare_button):
            control.setEnabled(active and self.room is not None)

    def host(self):
        if not self.interface.currentData():
            self.status.setText('No local IPv4 connection was found. Connect to a local network first.')
            return
        ok = QMessageBox.question(self,'Host a temporary study room?',
            'Seneca will listen on the selected local network address for up to four hours. '
            'Only invited classmates can join. Each shared item and discussion message is visible to everyone in the room.')
        if ok != QMessageBox.StandardButton.Yes:
            return
        try:
            self.room = Room(self.interface.currentData(),self.title.text(),self.alias.text())
        except (OSError,ValueError) as error:
            self.status.setText(str(error))
            return
        self.imported.clear()
        self.timer.start()
        self.render(self.room.state())
        self.status.setText('Room open. Create an invite for each classmate.')
        self.sync()

    def invite(self):
        if self.room is None:
            return
        try:
            code = self.room.issue().encode()
        except ValueError as error:
            self.status.setText(str(error))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('One-time classmate invite')
        dialog.setMinimumWidth(460)
        layout = QVBoxLayout(dialog)
        note = QLabel('Send this one-time code privately. It expires in 15 minutes.')
        note.setWordWrap(True)
        layout.addWidget(note)
        line = QLineEdit(code)
        line.setReadOnly(True)
        line.setAccessibleName('Study room invitation')
        layout.addWidget(line)
        line.selectAll()
        from PySide6.QtWidgets import QApplication
        button(layout,'Copy invite',lambda:QApplication.clipboard().setText(code))
        button(layout,'Done',dialog.accept)
        dialog.exec()
        self.render(self.room.state())

    def join(self):
        code,ok = QInputDialog.getText(self,'Join a local group','Invitation code')
        if not ok:
            return
        try:
            invite = Invite.parse(code)
            from .workspace_core import text
            alias = text(self.alias.text(),40)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.imported.clear()
        self.transmit(invite,'join',alias=alias)

    def transmit(self, invite, op, **fields):
        if self.pending:
            return
        self.pending = True
        self.sync()
        epoch = self.epoch
        def worker():
            try:
                value = request(invite,op,**fields)
                session = value.pop('session',None)
                next_invite = replace(invite,token=session) if session else None
                if op=='join' and next_invite is None:
                    raise ValueError('The host did not return a room session.')
                if self.epoch!=epoch and next_invite:
                    request(next_invite,'leave')
                    return
                self.result.emit(epoch,(op,value,next_invite),None)
            except (ValueError,OSError,RuntimeError) as error:
                try:
                    self.result.emit(epoch,(op,None,None),(str(error),isinstance(error,PermissionError)))
                except RuntimeError:
                    pass
        threading.Thread(target=worker,daemon=True).start()

    def receive(self, epoch, response, error):
        if epoch!=self.epoch:
            return
        self.pending = False
        op,value,session = response
        if error:
            if error[1]:
                self.disconnect()
            self.status.setText(error[0])
        else:
            if session:
                self.remote = session
                self.timer.start()
                self.status.setText('Connected. The room can see what you choose to post or share.')
            if op=='message':
                self.message.clear()
            self.render(value)
        self.sync()

    def action(self, op, **fields):
        try:
            if self.room:
                self.render(self.room.act(None,op,fields))
                if op=='message':
                    self.message.clear()
            elif self.remote:
                self.transmit(self.remote,op,**fields)
        except (PermissionError,ValueError) as error:
            self.status.setText(str(error))

    def poll(self):
        if self.room and self.room.closed:
            self.disconnect()
            self.status.setText('This study room ended.')
        else:
            self.action('state')

    def render(self,value):
        if value==self.state:
            return
        self.state = value
        member = selection(self.members)
        active = selection(self.materials)
        self.members.clear()
        self.materials.clear()
        self.content.clear()
        if not value:
            self.chat.clear()
            return
        row_item(self.members,value['host']+' · Host',None)
        for guest in value['members']:
            if guest['alias'] or self.room:
                item = row_item(self.members,guest['alias'] or 'Unused invite',guest['id'])
                if guest['id']==member:
                    self.members.setCurrentItem(item)
        for material in value['materials']:
            item = row_item(self.materials,f"{material['title']} · {material['alias']}", material['id'])
            if material['id']==active:
                self.materials.setCurrentItem(item)
        messages = '\n\n'.join(f"{m['alias']}\n{m['body']}" for m in value['messages'])
        if self.chat.toPlainText()!=messages:
            self.chat.setPlainText(messages)
            self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())

    def selected_material(self):
        identity = selection(self.materials)
        return next((m for m in self.state.get('materials',[]) if m['id']==identity),None)

    def preview(self,*_):
        item = self.selected_material()
        if not item:
            return
        body = item['body'] if item['type']=='note' else '\n\n'.join(q.get('question',q.get('front','')) for q in item['items'])
        self.content.setPlainText(body)

    def remove_guest(self):
        identity = selection(self.members)
        if self.room and identity and QMessageBox.question(self,'Remove access?',
                'This invitation or participant will no longer be able to open the room.')==QMessageBox.StandardButton.Yes:
            self.room.remove(identity)
            self.poll()

    def unshare(self):
        selected = self.selected_material()
        if selected:
            self.action('unshare',id=selected['id'])

    def share(self):
        data = self.owner.workspace().data
        choices = [('Note · '+n['title'], {'type':'note','title':n['title'],'body':n['body']}) for n in data.get('brain_notes',[]) if n['body'].strip()]
        choices += [('Practice · '+d['name'], {'type':'practice','title':d['name'],'kind':d['kind'],'items':d['items'],
                        'key_reviewed':d['key_reviewed']}) for d in data['decks']]
        if not choices:
            self.status.setText('Create a local note or practice set first.')
            return
        labels = [f'{i+1}. {choice[0]}' for i,choice in enumerate(choices)]
        title,ok = QInputDialog.getItem(self,'Select material to share','Choose one item',labels,editable=False)
        if not ok:
            return
        try:
            shared = material(choices[labels.index(title)][1])
        except ValueError as error:
            self.status.setText(str(error)+' You can share a shorter copy as a new note.')
            return
        dialog = QMessageBox(self)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setWindowTitle('Share this with the room?')
        dialog.setText(shared['title'])
        dialog.setInformativeText('Everyone with room access will be able to read and save a copy.')
        dialog.setDetailedText(shared.get('body') or '\n\n'.join(str(row) for row in shared.get('items',[])))
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        if dialog.exec()==QMessageBox.StandardButton.Ok:
            self.action('share',material=shared)

    def keep(self):
        item = self.selected_material()
        if not item:
            return
        model = self.owner.workspace()
        if item['type']=='note':
            if QMessageBox.question(self,'Save a local copy?',
                    'Keep this material as a private, unfiled Second Brain note?') == QMessageBox.StandardButton.Yes:
                note = new_note(model.data,item['title'][:101]+' · '+key()[:8],item['body'],tags=('inbox','room'),origin='import')
                self.owner.save_workspace()
                self.owner.open_brain()
                self.owner.brain.open_note(note['id'])
            return
        deck = next((d for d in model.data['decks'] if d['id']==self.imported.get(item['id'])),None)
        if deck is None:
            if QMessageBox.question(self,'Practice privately?',
                    'Save a local practice set for private attempts and spaced review? Other participants cannot see your answers.') != QMessageBox.StandardButton.Yes:
                return
            deck = model.add_deck(item['title'][:80],item['kind'],item['items'],verified=False)
            self.imported[item['id']] = deck['id']
            self.owner.save_workspace()
        from .workspace_window import PracticeSession
        dialog = PracticeSession(model,deck,self.owner.save_workspace,self)
        dialog.exec()
        dialog.deleteLater()

    def send_message(self):
        if self.message.text().strip():
            self.action('message',body=self.message.text())

    def disconnect(self):
        self.timer.stop()
        self.epoch += 1
        self.pending = False
        room,self.room = self.room,None
        remote,self.remote = self.remote,None
        if room:
            threading.Thread(target=room.close,daemon=True).start()
        if remote:
            def leave():
                try:
                    request(remote,'leave')
                except (OSError,ValueError):
                    pass
            threading.Thread(target=leave,daemon=True).start()
        self.render({})
        self.sync()

    def leave(self):
        if self.room and QMessageBox.question(self,'End the room?',
                'This disconnects all guests and clears materials and discussion from the room.') != QMessageBox.StandardButton.Yes:
            return
        self.disconnect()
        self.status.setText('No room connected.')

    def closeEvent(self,event):
        self.disconnect()
        super().closeEvent(event)
