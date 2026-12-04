"""Original local-check terminal. No shell passthrough or model-driven actions."""
import json,threading
from PySide6.QtCore import Qt,QObject,QProcess,QTimer,Signal
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPlainTextEdit,QLineEdit,QPushButton,QFileDialog,QMessageBox,QApplication
from .ui.components import role
from .security_core import SCRIPTS,hash_plan,hash_file
from .windows_tools import powershell
from .tool_files import ToolCancelled
from .theme import PanelHeader


class SecurityRunner(QObject):
    result=Signal(int,object)
    error=Signal(int,str)
    def __init__(self,parent=None):
        super().__init__(parent);self.epoch=0;self.process=None;self.cancel_event=None;self.buffer=bytearray();self.hashing=False
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.timeout)
    @property
    def busy(self):return self.process is not None or self.hashing
    def query(self,command):
        if command not in SCRIPTS:raise ValueError('Choose one of the fixed local checks.')
        if self.busy:raise ValueError('Stop or wait for the current check.')
        program=powershell();self.epoch+=1;token=self.epoch;self.buffer.clear()
        process=QProcess(self);self.process=process
        process.readyReadStandardOutput.connect(lambda:self.read(process))
        process.finished.connect(lambda code,*_:self.finished(process,token,code));process.errorOccurred.connect(lambda *_:self.process_error(process,token))
        process.start(program,['-NoLogo','-NoProfile','-NonInteractive','-Command',SCRIPTS[command]]);self.timer.start(20000)
        return token
    def read(self,process):
        if process is not self.process:return
        self.buffer.extend(bytes(process.readAllStandardOutput()))
        if len(self.buffer)>128*1024:self.process_error(process,self.epoch)
    def finished(self,process,token,code):
        if process is not self.process:process.deleteLater();return
        self.read(process)
        if process is not self.process:return
        self.process=None;self.timer.stop();process.deleteLater();raw=bytes(self.buffer);self.buffer.clear()
        try:
            if code!=0:raise ValueError()
            result=json.loads(raw.decode('utf-8-sig'))
            if not isinstance(result,dict):raise ValueError()
        except (ValueError,UnicodeError):self.error.emit(token,'Windows could not report this check. No settings were changed.');return
        self.result.emit(token,result)
    def process_error(self,process,token):
        if process is self.process:self.cancel();self.error.emit(token,'The Windows status query could not finish. No settings were changed.')
    def hash(self,plan):
        if self.busy:raise ValueError('Stop or wait for the current check.')
        self.epoch+=1;token=self.epoch;event=threading.Event();self.cancel_event=event;self.hashing=True
        def work():
            try:result=hash_file(plan,event)
            except ToolCancelled:result={'status':'Hash cancelled'}
            except (OSError,ValueError):
                try:self.error.emit(token,'The selected file could not be hashed or changed after review.')
                except RuntimeError:pass
                return
            try:self.result.emit(token,result)
            except RuntimeError:pass
        threading.Thread(target=work,daemon=True,name='SenecaLocalHash').start();return token
    def settled(self,token):
        if token==self.epoch:self.hashing=False;self.cancel_event=None
    def timeout(self):
        process=self.process
        if process:self.process_error(process,self.epoch)
    def cancel(self):
        self.epoch+=1;self.timer.stop()
        if self.cancel_event:self.cancel_event.set()
        self.cancel_event=None;self.hashing=False
        process=self.process;self.process=None;self.buffer.clear()
        if process:process.kill();process.deleteLater()


class SecurityWindow(QWidget):
    def __init__(self,owner):
        super().__init__(owner)
        self.runner=SecurityRunner(self);self.token=None
        self.runner.result.connect(self.receive);self.runner.error.connect(self.failure)
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Local device checks','Security','Know what your device reports.'))
        note=QLabel('Read-only local checks. Results are not sent to AI or saved as chat. Windows status is not a full security audit. Connection output includes local/remote addresses and process IDs.');note.setWordWrap(True);layout.addWidget(note)
        row=QHBoxLayout()
        for name,command in [('Security status','security'),('Connection information','connections'),('File SHA-256…','hash')]:
            button=QPushButton(name);button.clicked.connect(lambda _,c=command:self.run(c));row.addWidget(button)
        layout.addLayout(row);self.output=QPlainTextEdit();self.output.setReadOnly(True);self.output.document().setMaximumBlockCount(2000);self.output.setAccessibleName('Local security results');role(self.output, 'terminal');layout.addWidget(self.output,1)
        row=QHBoxLayout();self.command=QLineEdit();self.command.setPlaceholderText('help · security · connections · hash · clear · stop');self.command.returnPressed.connect(self.submit);row.addWidget(self.command,1)
        run=QPushButton('Run');run.clicked.connect(self.submit);row.addWidget(run);layout.addLayout(row)
        row=QHBoxLayout();stop=QPushButton('Stop check');stop.clicked.connect(self.cancel);row.addWidget(stop)
        copy=QPushButton('Copy visible results');copy.clicked.connect(lambda:QApplication.clipboard().setText(self.output.toPlainText()));row.addWidget(copy)
        layout.addLayout(row)
        self.run('help')
    @property
    def busy(self):return self.runner.busy
    def submit(self):command=self.command.text().strip().casefold();self.command.clear();self.run(command)
    def run(self,command):
        if command=='help':self.output.appendPlainText('SENECA LOCAL CHECKS\nsecurity — Defender and firewall status reported by Windows\nconnections — interfaces and up to 100 established TCP connections\nhash — choose and review one local regular file for SHA-256\nclear — clear this local result view\nstop — cancel the active check\nOnly these built-in commands are accepted.');return
        if command=='clear':self.output.clear();return
        if command=='stop':self.cancel();return
        if command not in {'security','connections','hash'}:self.output.appendPlainText('Unknown command. Type help for the built-in local checks.');return
        if self.runner.busy:self.output.appendPlainText('Wait for or stop the current check.');return
        if command=='hash':
            path,_=QFileDialog.getOpenFileName(self,'Choose one local file to hash')
            if not path:return
            try:plan=hash_plan(path)
            except (OSError,ValueError) as error:self.output.appendPlainText(str(error));return
            if QMessageBox.question(self,'Hash selected file?',f'Read this file locally to calculate SHA-256?\n{plan[0]}\n{plan[1][2]:,} bytes\nNo file contents will be displayed or uploaded.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
            self.token=self.runner.hash(plan)
        else:
            try:self.token=self.runner.query(command)
            except (OSError,ValueError) as error:self.output.appendPlainText(str(error));return
        self.output.appendPlainText('> '+command+'\nChecking locally…')
    def receive(self,token,value):
        self.runner.settled(token)
        if token!=self.token:return
        self.token=None;self.output.appendPlainText(json.dumps(value,indent=2,ensure_ascii=False))
    def failure(self,token,message):
        self.runner.settled(token)
        if token!=self.token:return
        self.token=None;self.output.appendPlainText(message)
    def cancel(self):self.runner.cancel();self.token=None;self.output.appendPlainText('Check cancelled. Results stay local.')
    def hideEvent(self,event):self.runner.cancel();self.token=None;super().hideEvent(event)
    def reject(self):self.runner.cancel();self.token=None;super().reject()
