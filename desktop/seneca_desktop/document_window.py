"""Reviewed local document extraction in a cancellable bounded child process."""
import multiprocessing,queue,time,shutil
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QSpinBox,QPushButton,QPlainTextEdit,QComboBox,QCheckBox,QFileDialog
from .document_core import inspect_document,document_worker
from .theme import role


class DocumentImport(QDialog):
    def __init__(self,path,parent=None):
        super().__init__(parent);self.setWindowTitle('Review study document');self.resize(650,650)
        self.path,self.identity=inspect_document(path);self.document=None;self.process=None;self.queue=None
        layout=QVBoxLayout(self);note=QLabel('Read only the selected document and page range below. Nothing is sent to AI. You can inspect the extracted text before adding this snapshot to your workspace.');note.setWordWrap(True);layout.addWidget(note)
        name=QLabel(self.path+f'\n{self.identity[2]:,} bytes');name.setTextFormat(Qt.TextFormat.PlainText);name.setWordWrap(True);layout.addWidget(name)
        row=QHBoxLayout();row.addWidget(QLabel('Pages / slides / 80-line sections'))
        self.first=QSpinBox();self.first.setRange(1,10000);self.first.setValue(1);row.addWidget(self.first)
        self.last=QSpinBox();self.last.setRange(1,10000);self.last.setValue(20);row.addWidget(self.last);layout.addLayout(row)
        self.ocr=QCheckBox('Use local OCR for scanned pages or slide images')
        self.ocr.setVisible(Path(self.path).suffix.casefold() in {'.pdf','.pptx'})
        self.ocr_tool=shutil.which('tesseract') or ''
        self.ocr.toggled.connect(self.ocr_changed)
        layout.addWidget(self.ocr)
        self.choose_ocr=QPushButton('Choose Tesseract executable…')
        self.choose_ocr.clicked.connect(self.select_ocr)
        self.choose_ocr.hide()
        layout.addWidget(self.choose_ocr)
        self.read=QPushButton('Read selected range');self.read.clicked.connect(self.extract);layout.addWidget(self.read)
        self.preview=QPlainTextEdit();self.preview.setReadOnly(True);self.preview.setAccessibleName('Extracted document text');layout.addWidget(self.preview,1)
        self.status=role(QLabel('No document content has been read yet. Enable local OCR to extract supported scanned pages and slide images.'),'status');self.status.setWordWrap(True);layout.addWidget(self.status)
        row=QHBoxLayout();self.add=QPushButton('Add reviewed snapshot to workspace');self.add.setEnabled(False);self.add.clicked.connect(self.accept);row.addWidget(self.add)
        cancel=QPushButton('Cancel');cancel.clicked.connect(self.reject);row.addWidget(cancel);layout.addLayout(row)
        self.timer=QTimer(self);self.timer.setInterval(100);self.timer.timeout.connect(self.poll)
    def ocr_changed(self,enabled):
        self.choose_ocr.setVisible(enabled)
        if enabled and self.last.value()-self.first.value()>=8:
            self.last.setValue(min(10000,self.first.value()+7))

    def select_ocr(self):
        path,_=QFileDialog.getOpenFileName(self,'Choose local Tesseract')
        if path and Path(path).name.casefold() in {'tesseract','tesseract.exe'}:
            self.ocr_tool=path
            self.status.setText('Local OCR engine selected.')

    def extract(self):
        if self.process:return
        if self.last.value()<self.first.value() or self.last.value()-self.first.value()>=50:self.status.setText('Choose at most 50 pages, with the end after the start.');return
        options=(self.path,self.first.value(),self.last.value(),self.identity)
        worker=document_worker
        if self.ocr.isChecked():
            if not self.ocr_tool:
                self.status.setText('Install Tesseract or select its local executable to run OCR.');return
            if self.last.value()-self.first.value()>=8:
                self.status.setText('Choose no more than 8 pages or slides for OCR.');return
            from .document_ocr import ocr_worker
            worker=ocr_worker
            options+=(self.ocr_tool,)
        context=multiprocessing.get_context('spawn');self.queue=context.Queue(maxsize=1)
        self.process=context.Process(target=worker,args=options+(self.queue,),daemon=True)
        self.document=None;self.add.setEnabled(False);self.read.setEnabled(False);self.started=time.monotonic()
        self.process.start();self.status.setText('Extracting selected text locally…');self.timer.start()
    def poll(self):
        try:result=self.queue.get_nowait()
        except queue.Empty:
            if time.monotonic()-self.started>45:self.stop();self.status.setText('Extraction timed out. Choose fewer pages or a simpler text copy.')
            elif self.process.exitcode is not None:self.stop();self.status.setText('The document reader stopped. Try a simpler text copy.')
            return
        self.stop()
        if not result.get('ok'):self.status.setText(result.get('error','The document could not be read.'));return
        self.document=result['document'];self.preview.setPlainText('\n\n'.join('['+p['label']+']\n'+p['text'] for p in self.document['pages']))
        self.status.setText(f"Read {len(self.document['pages'])} section(s) from {self.document['total_pages']}. Review before adding. No AI request was made.");self.add.setEnabled(True)
    def stop(self):
        self.timer.stop()
        if self.process:
            if self.process.is_alive():self.process.terminate()
            self.process.join(.1);self.process.close();self.process=None
        if self.queue:self.queue.close();self.queue=None
        self.read.setEnabled(True)
    def reject(self):self.stop();self.document=None;super().reject()
    def closeEvent(self,event):self.stop();self.document=None;event.accept()


class SourceWindow(QDialog):
    def __init__(self,excerpts,answer='',parent=None,history=None):
        super().__init__(parent);self.setWindowTitle('Seneca · Source excerpts');self.resize(680,650)
        layout=QVBoxLayout(self)
        self.choices=history or [('Current reply',excerpts,answer)]
        self.selector=QComboBox();self.selector.addItems([item[0] for item in self.choices]);self.selector.setCurrentIndex(len(self.choices)-1);layout.addWidget(self.selector)
        self.summary=QLabel();self.summary.setWordWrap(True);self.summary.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.summary)
        from .conversation_view import ConversationView
        self.evidence = ConversationView(dark=False)
        self.evidence.setAccessibleName('Reply with source claims and checked quotes')
        layout.addWidget(self.evidence, 2)
        self.preview=QPlainTextEdit();self.preview.setReadOnly(True)
        self.preview.setAccessibleName('Exact source excerpts supplied to the tutor')
        layout.addWidget(self.preview,1)
        close=QPushButton('Back');close.clicked.connect(self.close);layout.addWidget(close)
        self.selector.currentIndexChanged.connect(self.render);self.render()
    def render(self,*_):
        from .document_core import citation_check
        _,excerpts,answer=self.choices[self.selector.currentIndex()]
        cited,unknown=citation_check(answer,excerpts)
        summary='These are the actual excerpts supplied with this reply’s request. Check their wording and the answer’s reasoning.'
        if not excerpts:summary='No source excerpts were stored for this reply.'
        if unknown:summary+=' Unavailable citations in the answer: '+', '.join(unknown)+'.'
        elif excerpts and not cited:summary+=' The reply did not include a supported citation.'
        self.summary.setText(summary)
        self.evidence.clear()
        self.evidence.setVisible(bool(answer))
        self.evidence.append_tutor_reply('Reply', answer, excerpts)
        self.evidence.verticalScrollBar().setValue(0)
        self.preview.setPlainText('\n\n'.join('['+e.citation+'] '+e.name+' · '+e.label+'\n'+e.text for e in excerpts))
