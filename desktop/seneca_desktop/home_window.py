"""The student destinations share a single native window."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget,
)

from .geometry import Rect, clamp_position
from .theme import WORK_WINDOW, restore_window, role
from .ui.components import SecondaryButton, Sidebar, panel_layout
from .ui.tokens import SPACE


class HomeWindow(QDialog):
    destinations = ('Today', 'Classes', 'Quizzes', 'Chat', 'Calendar', 'Projects', 'Opportunities')

    def __init__(self, owner):
        super().__init__(owner, WORK_WINDOW)
        self.owner = owner
        self.setWindowTitle('Seneca · Home')
        self.setMinimumSize(420, 360)
        self.resize(1100, 720)

        shell = QHBoxLayout(self)
        shell.setContentsMargins(SPACE, SPACE, SPACE, SPACE)
        shell.setSpacing(SPACE)
        self.sidebar = sidebar = Sidebar()
        sidebar.setProperty('surface', 'home')
        nav = panel_layout(sidebar, compact=True)
        nav.addWidget(role(QLabel('Seneca'), 'homeWordmark'))
        self.buttons = QButtonGroup(self)
        self.navigation = {}
        for index, name in enumerate(self.destinations):
            button = role(SecondaryButton(name), 'homeNavigation')
            button.setCheckable(True)
            self.buttons.addButton(button, index)
            button.clicked.connect(lambda _checked, name=name: owner.open_home(name))
            nav.addWidget(button)
            self.navigation[name] = button
        nav.addStretch()
        self.streak = role(QLabel(), 'homeWordmark')
        self.streak.setAccessibleName('Study streak')
        nav.addWidget(self.streak)
        self.streak.hide()
        settings = SecondaryButton('⚙  Settings')
        settings.setAccessibleName('Settings')
        settings.clicked.connect(owner.open_preferences)
        nav.addWidget(settings)
        shell.addWidget(sidebar)

        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE)
        self.header = QWidget()
        bar = QHBoxLayout(self.header)
        bar.setContentsMargins(SPACE, 0, SPACE, 0)
        self.heading = role(QLabel(), 'title')
        bar.addWidget(self.heading, 1)
        self.focus = owner.ensure_study().focus
        bar.addWidget(self.focus)
        self.focus.show()
        column.addWidget(self.header)

        self.back_button = SecondaryButton('')
        self.back_button.setAutoDefault(False)
        self.back_button.clicked.connect(self.back)
        self.back_button.hide()
        column.addWidget(self.back_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.pages = QStackedWidget()
        column.addWidget(self.pages, 1)
        shell.addWidget(content, 1)
        self.section = 'Today'
        self.setup_active = False

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(350)
        self.save_timer.timeout.connect(self.save_geometry)

        self.restore_geometry()

    def refresh_streak(self, now):
        from .beta_core import active_days, streak
        days = active_days(self.owner.workspace().data, now)
        count = streak(days, now.date())
        self.streak.setText(f'{count} study '+('day' if count == 1 else 'days') if count else 'Welcome back' if days else '')
        self.streak.setVisible(bool(days))

    def show_page(self, section, widget, *, detail=None):
        setup = getattr(self.owner, 'setup', None)
        if self.setup_active and setup is not None and widget is not setup:
            restore_window(self)
            return
        self.setup_active = widget is setup
        self.sidebar.setVisible(not self.setup_active)
        self.header.setVisible(not self.setup_active)
        self.section = section
        self.navigation[section].setChecked(True)
        self.heading.setText(detail or section)
        self.back_button.setText(f'Back to {section}')
        self.back_button.setVisible(detail is not None and not self.setup_active)
        if self.pages.indexOf(widget) < 0:
            self.pages.addWidget(widget)
        self.pages.setCurrentWidget(widget)
        widget.show()
        screen = QGuiApplication.screenAt(self.frameGeometry().center()) if getattr(self,'_opened_from_seneca',False) else None
        restore_window(self, screen=screen)

    def keyPressEvent(self, event):
        if self.setup_active and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # A QDialog otherwise forwards Return to its default button.
            focused = self.focusWidget()
            if focused is not None and focused.isVisible() and focused.inherits('QPushButton'):
                focused.click()
            event.accept()
            return
        super().keyPressEvent(event)

    def back(self):
        self.owner.open_home(self.section)

    def restore_geometry(self):
        profile = self.owner.profile
        geometry = profile.data.get('home_geometry') if profile else None
        if not isinstance(geometry, list) or len(geometry) != 4 or any(type(v) is not int for v in geometry):
            return
        x, y, width, height = geometry
        screen = next((s for s in QGuiApplication.screens() if s.availableGeometry().contains(x, y)), None)
        screen = screen or self.owner.screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.resize(min(max(width, 420), area.width()), min(max(height, 360), area.height() - 28))
        work = Rect(area.x(), area.y(), area.width(), area.height())
        self.move(*clamp_position(x, y, self.width(), self.height() + 28, work))
        self._opened_from_seneca = True

    def save_geometry(self):
        if self.owner.profile and self.isVisible() and not self.isMinimized() and not self.isMaximized():
            self.owner.profile.put('home_geometry', [self.x(),self.y(),self.width(),self.height()])

    def moveEvent(self, event):
        super().moveEvent(event)
        if hasattr(self, 'save_timer'):
            self.save_timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'save_timer'):
            self.save_timer.start()

    def closeEvent(self, event):
        self.save_geometry()
        self.owner.save_all()
        super().closeEvent(event)
