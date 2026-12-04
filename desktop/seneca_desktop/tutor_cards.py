"""The same draft actions in Home chat and the companion reply."""

from PySide6.QtWidgets import QGridLayout, QPushButton, QWidget

from .tutor_guidance import ACTIONS


class TutorCards(QWidget):
    def __init__(self, choose, *, compact=False):
        super().__init__()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.buttons = {}
        columns = 2 if compact else 4
        for index, (action, (label, _)) in enumerate(ACTIONS.items()):
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.setToolTip('Prepares a draft for you to review and send.')
            button.clicked.connect(lambda _checked, action=action: choose(action))
            layout.addWidget(button, index // columns, index % columns)
            self.buttons[action] = button
