"""Explicit, editable review of examples before any local tutor training."""
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QListWidget, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from .backup_crypto import password_bytes
from .exchange_files import write_new_bytes
from .local_training import MAX_EXAMPLES, MAX_FILE_BYTES, MIN_EXAMPLES, clean_example, eligible_examples, pack_examples
from .privacy import policy


class TrainingWindow(QDialog):
    def __init__(self, study):
        super().__init__(study)
        self.setWindowTitle('Local tutor training')
        self.resize(830, 610)
        self.study = study
        self.examples = list(eligible_examples(study.library.records, policy(study)['terms']))
        self.approved = {}
        layout = QVBoxLayout(self)
        introduction = QLabel('Choose examples from saved conversations. Check the tutor’s reasoning and remove personal details. Use only replies you have permission to train on.')
        introduction.setWordWrap(True)
        layout.addWidget(introduction)

        panes = QHBoxLayout()
        self.exchanges = QListWidget()
        self.exchanges.setAccessibleName('Saved exchanges available for review')
        self.exchanges.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.exchanges.setMinimumWidth(220)
        self.exchanges.addItems([question.splitlines()[0][:85] for question, _ in self.examples])
        panes.addWidget(self.exchanges, 1)
        fields = QVBoxLayout()
        self.question = self.text_field(fields, 'Question')
        self.answer = self.text_field(fields, 'Tutor answer')
        self.include = QPushButton('Approve this example')
        self.include.clicked.connect(self.approve)
        self.remove = QPushButton('Remove from training set')
        self.remove.clicked.connect(self.remove_current)
        review = QHBoxLayout()
        review.addWidget(self.include)
        review.addWidget(self.remove)
        fields.addLayout(review)
        panes.addLayout(fields, 2)
        layout.addLayout(panes, 1)

        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.consent = QCheckBox('I reviewed the selected examples and can use them for training.')
        self.consent.toggled.connect(self.refresh)
        layout.addWidget(self.consent)
        explanation = QLabel('Export a password-protected training file for the optional local trainer. Your saved chats stay in Seneca.')
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        actions = QHBoxLayout()
        self.save_file = QPushButton('Export approved examples…')
        self.save_file.clicked.connect(self.export)
        actions.addWidget(self.save_file)
        actions.addStretch()
        close = QPushButton('Close')
        close.clicked.connect(self.reject)
        actions.addWidget(close)
        layout.addLayout(actions)

        self.exchanges.currentRowChanged.connect(self.load_example)
        self.question.textChanged.connect(self.revoke_edited_example)
        self.answer.textChanged.connect(self.revoke_edited_example)
        self.exchanges.setCurrentRow(0)
        self.load_example(self.exchanges.currentRow())

    @staticmethod
    def text_field(layout, title):
        label = QLabel(title)
        field = QPlainTextEdit()
        field.setAccessibleName(title)
        label.setBuddy(field)
        layout.addWidget(label)
        layout.addWidget(field, 1 if title == 'Question' else 2)
        return field

    def load_example(self, row):
        valid = row >= 0
        question, answer = self.approved.get(row, self.examples[row]) if valid else ('', '')
        with QSignalBlocker(self.question), QSignalBlocker(self.answer):
            self.question.setPlainText(question)
            self.answer.setPlainText(answer)
        self.question.setEnabled(valid)
        self.answer.setEnabled(valid)
        self.refresh()

    def current_text(self):
        return self.question.toPlainText(), self.answer.toPlainText()

    def refresh(self):
        row = self.exchanges.currentRow()
        count = len(self.approved)
        self.include.setEnabled(row >= 0 and (row in self.approved or count < MAX_EXAMPLES))
        self.remove.setEnabled(row in self.approved)
        self.save_file.setEnabled(count >= MIN_EXAMPLES and self.consent.isChecked())
        status = f'{count} approved. Choose at least {MIN_EXAMPLES} exchanges.'
        if not self.examples:
            status = 'No eligible exchanges yet. Save a few tutor conversations and return here.'
        self.status.setText(status)

    def revoke_edited_example(self):
        row = self.exchanges.currentRow()
        if row in self.approved:
            del self.approved[row]
            self.consent.setChecked(False)
            self.exchanges.item(row).setText(self.examples[row][0].splitlines()[0][:85])
            self.refresh()
            self.status.setText('This example changed. Approve it again when you finish editing.')

    def approve(self):
        row = self.exchanges.currentRow()
        if row < 0 or (row not in self.approved and len(self.approved) >= MAX_EXAMPLES):
            return
        try:
            pair, redactions = clean_example(*self.current_text(), policy(self.study)['terms'])
        except ValueError as error:
            self.status.setText(str(error))
            return
        if redactions:
            self.question.setPlainText(pair[0])
            self.answer.setPlainText(pair[1])
            self.status.setText('Seneca hid detected private information. Review the changes and approve again.')
            return
        if any(index != row and pair == other for index, other in self.approved.items()):
            self.status.setText('This exchange is already approved.')
            return
        self.approved[row] = pair
        self.consent.setChecked(False)
        self.exchanges.item(row).setText('✓ ' + pair[0].splitlines()[0][:85])
        self.load_example(row)

    def remove_current(self):
        row = self.exchanges.currentRow()
        self.approved.pop(row, None)
        self.consent.setChecked(False)
        self.exchanges.item(row).setText(self.examples[row][0].splitlines()[0][:85])
        self.load_example(row)

    def export(self):
        if not self.save_file.isEnabled():
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Export training examples', 'Seneca-training.seneca-training',
                                              'Seneca training files (*.seneca-training)')
        if not path:
            return
        if not path.casefold().endswith('.seneca-training'):
            path += '.seneca-training'
        password, accepted = QInputDialog.getText(self, 'Training password',
                                                   'Enter a password of 10–256 characters.', QLineEdit.EchoMode.Password)
        if not accepted:
            return
        try:
            password_bytes(password)
            confirmed, accepted = QInputDialog.getText(self, 'Confirm password',
                                                         'Enter the same password again.', QLineEdit.EchoMode.Password)
            if not accepted:
                return
            if confirmed != password:
                raise ValueError('Passwords do not match.')
            terms = policy(self.study)['terms']
            if any(clean_example(*pair, terms)[1] for pair in self.approved.values()):
                raise ValueError('A privacy setting has changed. Reopen the review and approve the redacted examples.')
            raw = pack_examples(list(self.approved.values()), password)
            write_new_bytes(path, raw, {'.seneca-training'}, MAX_FILE_BYTES)
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return
        self.status.setText('Encrypted examples saved. Use the local trainer to create your tutor adapter.')
