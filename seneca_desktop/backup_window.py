"""Explicit local export and non-destructive restore of reviewed study data."""
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QPushButton,QFileDialog,QPlainTextEdit,QDialogButtonBox,QCheckBox,QLineEdit,QFormLayout
from .theme import PanelHeader, role, WORK_WINDOW
from .profile import ProfileError
from .backup_core import encode,read_backup,write_backup,merge


class BackupWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,WORK_WINDOW);self.owner=owner;self.setWindowTitle('Seneca · Backup and restore');self.resize(590,500)
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Your work, kept close','Backup','Keep a copy. Carry your studies with you.'))
        note=QLabel('Export subjects, documents, assignments, practice schedules, chats and note drafts. Password protection is on by default. Keep the password: it cannot be recovered. Saved AI/Fish/transcription keys and all connection, device, startup and update settings are excluded. Restoring merges a separate copy without replacing your existing work or connections.');note.setWordWrap(True);layout.addWidget(note)
        self.protect=QCheckBox('Protect exported backups with a password');self.protect.setChecked(True);layout.addWidget(self.protect)
        export=role(QPushButton('Export study backup…'),'primary');export.clicked.connect(self.export);layout.addWidget(export)
        restore=QPushButton('Review and restore backup…');restore.clicked.connect(self.restore);layout.addWidget(restore)
        self.status=role(QLabel('No backup file has been read or written.'),'status');self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.status)
        close=QPushButton('Back');close.clicked.connect(self.close);layout.addWidget(close)
    def review(self,title,data):
        dialog=QDialog(self);dialog.setWindowTitle(title);dialog.resize(650,650);layout=QVBoxLayout(dialog)
        label=QLabel('Review the study contents below. Connection settings and API keys are not exported or restored. Text you typed into chats or documents can still contain personal information.');label.setWordWrap(True);layout.addWidget(label)
        preview=QPlainTextEdit();preview.setReadOnly(True);preview.setPlainText(json.dumps(data,indent=2,ensure_ascii=False));preview.setAccessibleName('Backup contents');layout.addWidget(preview,1)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        return dialog.exec()==QDialog.DialogCode.Accepted
    def export(self):
        try:
            self.owner.ensure_study().persist()
            if self.owner.brain:self.owner.brain.save()
            self.owner.save_workspace()
            data=dict(self.owner.profile.data) if self.owner.profile else {'workspace':self.owner.workspace().data,'chat_library':self.owner.ensure_study().library.export()}
            raw=encode(data)
            if not self.review('Review export · readable study backup',json.loads(raw)['data']):self.status.setText('Export cancelled. Nothing was written.');return
            if self.protect.isChecked():
                password=self.password(True)
                if password is None:return
                from .backup_crypto import encrypt
                raw=encrypt(raw,password)
            path,_=QFileDialog.getSaveFileName(self,'Choose a new backup filename','Seneca-study.seneca-backup','Seneca backup (*.seneca-backup)')
            if not path:return
            write_backup(path,raw);self.status.setText('Study backup saved. Keys and connection settings were excluded.')
        except (OSError,ValueError) as error:self.status.setText(str(error))
    def restore(self):
        if self.owner.profile is None:self.status.setText('Restore requires the Windows-protected profile. Export is still available.');return
        if self.owner.updater.busy():self.status.setText('Finish or pause active study, focus, voice or file work before restoring.');return
        path,_=QFileDialog.getOpenFileName(self,'Choose local Seneca study backup','','Seneca backups (*.seneca-backup *.json)')
        if not path:return
        try:
            try:imported=read_backup(path)
            except ValueError as error:
                if 'requires its password' not in str(error):raise
                password=self.password(False)
                if password is None:return
                imported=read_backup(path,password)
            if not self.review('Review restore · add separate copies',imported):self.status.setText('Restore cancelled. Nothing was changed.');return
            self.apply(imported);self.status.setText('Study data restored as separate copies. Existing work and all connections were kept.')
        except (OSError,ValueError,RuntimeError,ProfileError) as error:self.status.setText(str(error))
    def password(self,confirm):
        dialog=QDialog(self);dialog.setWindowTitle('Backup password');layout=QFormLayout(dialog)
        note=QLabel('Use 10–256 characters. This password is not saved by Seneca and cannot be recovered.');note.setWordWrap(True);layout.addRow(note)
        first=QLineEdit();first.setEchoMode(QLineEdit.EchoMode.Password);layout.addRow('Password',first)
        second=QLineEdit();second.setEchoMode(QLineEdit.EchoMode.Password)
        if confirm:layout.addRow('Confirm password',second)
        error=QLabel();layout.addRow(error);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);layout.addRow(buttons)
        buttons.rejected.connect(dialog.reject)
        def accept():
            from .backup_crypto import password_bytes
            try:password_bytes(first.text())
            except ValueError as e:error.setText(str(e));return
            if confirm and first.text()!=second.text():error.setText('The passwords do not match.');return
            dialog.accept()
        buttons.accepted.connect(accept)
        return first.text() if dialog.exec()==QDialog.DialogCode.Accepted else None

    def apply(self,imported):
        if self.owner.updater.busy():raise ValueError('Finish or pause active work before restoring.')
        if not self.owner.save_all():raise ValueError('Save your current data successfully before restoring.')
        profile=self.owner.profile;prepared=merge(profile.data,imported)
        # Atomic protected write succeeds before any in-memory controller changes.
        profile.timer.stop();profile.file.save(prepared)
        self.activate(prepared)

    def activate(self,prepared):
        self.owner.profile.data=prepared
        from .workspace_core import Workspace
        from .chat_history import ChatLibrary
        self.owner.workspace_model=Workspace(prepared['workspace']);study=self.owner.ensure_study()
        study.library=ChatLibrary(prepared);study.apply_chat(study.library.current['state'])
        if self.owner.workspace_view:self.owner.workspace_view.model=self.owner.workspace_model;self.owner.workspace_view.refresh()
        if self.owner.today:self.owner.today.refresh()
        if self.owner.brain:
            if self.owner.brain.board_window:self.owner.brain.board_window.close();self.owner.brain.board_window=None
            selected = self.owner.brain.current
            self.owner.brain.current = None
            self.owner.brain.open_epochs.clear()
            self.owner.brain.refresh_scope();self.owner.brain.refresh_list(select_id=selected,save_current=False);self.owner.brain.refresh_views()
        if self.owner.school:self.owner.school.refresh()
        if getattr(self.owner,'learning',None):self.owner.learning.load_session();self.owner.learning.refresh_courses()
        if self.owner.course_view:self.owner.course_view.refresh()
        if getattr(self.owner,'pilot',None):self.owner.pilot.refresh()
        self.owner.refresh_class_quiet()
