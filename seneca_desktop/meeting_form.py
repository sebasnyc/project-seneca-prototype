"""The recurring class form used during setup and from the timetable."""
from datetime import date, datetime

from PySide6.QtCore import QDate, QTime
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout,
    QGridLayout, QLabel, QTimeEdit, QWidget,
)

from .school_core import DAYS, manual_class, term_end


class MeetingForm(QDialog):
    def __init__(self, parent, classes, *, slot=None):
        super().__init__(parent)
        self.setWindowTitle('Schedule class')
        self.series = None

        first = slot.date() if slot else datetime.now().astimezone().date()
        hour = slot.hour if slot else 9
        form = QFormLayout(self)
        self.course = QComboBox()
        for name, identity in classes:
            self.course.addItem(name, identity)
        form.addRow('Class', self.course)
        days = QWidget()
        grid = QGridLayout(days)
        grid.setContentsMargins(0, 0, 0, 0)
        self.days = []
        for index, name in enumerate(DAYS):
            day = QCheckBox(name)
            day.setChecked(index == first.weekday())
            grid.addWidget(day, index // 3, index % 3)
            self.days.append(day)
        form.addRow('Repeats on', days)
        self.start = QTimeEdit(QTime(hour, 0))
        self.end = QTimeEdit(QTime(min(hour + 1, 23), 59 if hour == 23 else 0))
        self.first = QDateEdit(QDate(first.year, first.month, first.day))
        last = term_end(first)
        self.suggested_end = QDate(last.year, last.month, last.day)
        self.last = QDateEdit(self.suggested_end)
        for editor in (self.start, self.end):
            editor.setDisplayFormat('HH:mm')
        for editor in (self.first, self.last):
            editor.setCalendarPopup(True)
            editor.setDisplayFormat('MMM d, yyyy')
        self.first.dateChanged.connect(self.update_term_end)
        for label, editor in (('Starts', self.start), ('Ends', self.end),
                              ('First date', self.first), ('Last date', self.last)):
            form.addRow(label, editor)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        form.addRow(self.message)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setEnabled(bool(classes))
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def update_term_end(self, first):
        if self.last.date() != self.suggested_end:
            return
        end = term_end(date(first.year(), first.month(), first.day()))
        self.suggested_end = QDate(end.year, end.month, end.day)
        self.last.setDate(self.suggested_end)

    def save(self):
        if self.course.currentIndex() < 0:
            return
        try:
            self.series = manual_class(
                self.course.currentText(), self.course.currentData(),
                [index for index, box in enumerate(self.days) if box.isChecked()],
                self.start.time().toString('HH:mm'), self.end.time().toString('HH:mm'),
                self.first.date().toString('yyyy-MM-dd'), self.last.date().toString('yyyy-MM-dd'),
            )
        except ValueError as error:
            self.message.setText(str(error))
            self.message.show()
            return
        self.accept()
