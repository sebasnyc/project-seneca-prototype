"""The local focus clock shared by every study surface."""
from math import ceil
import time

from PySide6.QtCore import QObject, QTimer, Signal

from .tutor_core import FocusClock


class FocusTimer(QObject):
    changed = Signal()
    configured = Signal()
    completed = Signal(str)
    runningChanged = Signal(bool)

    def __init__(self, parent=None, *, now=time.monotonic):
        super().__init__(parent)
        self.clock = FocusClock(now)
        self.origin = 'focus'
        self.running = False
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.refresh)

    def configure(self, minutes, left=None, *, origin='focus'):
        self.pause()
        self.origin = origin
        self.clock.duration = minutes * 60
        self.clock.left = float(self.clock.duration if left is None else left)
        self.configured.emit()
        self.refresh()

    def restore(self, saved):
        minutes = saved.get('minutes', 25)
        if type(minutes) is not int or not 1 <= minutes <= 120:
            minutes = 25
        left = saved.get('focus_left')
        if type(left) not in (int, float) or not 0 <= left <= minutes * 60:
            left = None
        self.configure(minutes, left)

    def snapshot(self):
        return {'minutes': self.clock.duration // 60, 'focus_left': self.clock.remaining()}

    def toggle(self):
        if self.clock.started is None:
            self.clock.start()
        else:
            self.clock.pause()
        self.refresh()

    def pause(self):
        self.clock.pause()
        self.refresh()

    def reset(self):
        self.configure(self.clock.duration // 60)

    def refresh(self):
        completed = self.clock.poll_complete()
        running = self.clock.started is not None
        if running != self.running:
            self.running = running
            if running:
                self.timer.start()
            else:
                self.timer.stop()
            self.runningChanged.emit(running)
        self.changed.emit()
        if completed:
            self.completed.emit(self.origin)

    def seconds(self):
        return ceil(self.clock.remaining())
