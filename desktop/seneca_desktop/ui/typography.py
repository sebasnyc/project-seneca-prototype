"""Install the bundled Seneca typefaces and the shared application theme."""

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QWidget

from . import themes, tokens
from .style import stylesheet

FONTS = ('AtkinsonHyperlegibleNext.ttf', 'Oxanium.ttf', 'JetBrainsMono-Regular.ttf', 'JetBrainsMono-SemiBold.ttf')


def apply_typography(app, theme=None):
    root = Path(__file__).resolve().parents[1] / 'assets' / 'fonts'
    for filename in FONTS:
        QFontDatabase.addApplicationFont(str(root / filename))
    app.setProperty('senecaBodyFont', tokens.BODY_FONT)
    app.setProperty('senecaButtonFont', tokens.BODY_FONT)
    app.setProperty('senecaDisplayFont', tokens.DISPLAY_FONT)
    app.setProperty('senecaMonoFont', tokens.MONO_FONT)
    app.setStyle('Fusion')
    apply_theme(app, theme or themes.DEFAULT, rescale=False)
    apply_scale(app, 100)


def apply_palette(app):
    palette = QPalette()
    colors = {
        'Window': tokens.IVORY, 'Base': tokens.PAPER, 'AlternateBase': tokens.WASH,
        'Text': tokens.INK, 'WindowText': tokens.INK, 'ButtonText': tokens.INK,
        'Button': tokens.PAPER, 'Highlight': tokens.TEAL_WASH,
        'HighlightedText': tokens.INK, 'ToolTipBase': tokens.NIGHT,
        'ToolTipText': tokens.NIGHT_INK, 'PlaceholderText': tokens.MUTED,
        'Link': tokens.TEAL, 'LinkVisited': tokens.TEAL_DEEP,
        'Mid': tokens.BORDER, 'Dark': tokens.BORDER_STRONG, 'Light': tokens.PAPER,
    }
    for name, color in colors.items():
        palette.setColor(getattr(QPalette.ColorRole, name), QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(tokens.DISABLED_INK))
    app.setPalette(palette)


def apply_theme(app, name, *, rescale=True):
    themes.use(name)
    app.setProperty('senecaTheme', themes.current)
    apply_palette(app)
    if rescale:
        apply_scale(app, app.property('senecaScale') or 100)
    for widget in app.allWidgets():
        QWidget.update(widget)
    return themes.current


def apply_scale(app, percent):
    percent = max(90, min(150, int(percent)))
    ratio = percent / 100
    app.setProperty('senecaScale', percent)
    font = QFont(tokens.BODY_FONT)
    font.setPixelSize(round(tokens.BODY * ratio))
    app.setFont(font)
    app.setStyleSheet(stylesheet(ratio))


def diagram_font(size, *, bold=False):
    font = QFont(tokens.BODY_FONT)
    font.setPixelSize(size)
    font.setBold(bold)
    return font
