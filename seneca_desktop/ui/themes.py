"""Selectable color themes for the native interface and Seneca's accent lights."""
from . import tokens

KEYS = ('IVORY', 'PAPER', 'WASH', 'SUNKEN', 'HOVER', 'PRESSED', 'SELECTED', 'DISABLED_BG',
        'BORDER', 'BORDER_STRONG', 'INK', 'MUTED', 'DISABLED_INK',
        'GOLD', 'GOLD_HOVER', 'GOLD_LINE', 'GOLD_DEEP', 'GOLD_WASH', 'ON_ACCENT',
        'TEAL', 'TEAL_DEEP', 'TEAL_WASH', 'RED',
        'NIGHT', 'NIGHT_LINE', 'NIGHT_INK', 'NIGHT_SELECT')

DEFAULT = 'Seneca Ivory'

THEMES = {
    'Seneca Ivory': dict(
        dark=False, avatar={'accent': '#77D7CC', 'circuit': '#CFA451', 'shell': '#F9F2E2', 'trim': '#D4B16B', 'dark': '#343E3C', 'barrel': '#242C2C', 'seams': '#697168', 'lens': '#D7A249', 'glow': '#E0A035', 'ink': '#383930'},
        IVORY='#F6F1E7', PAPER='#FFFDF8', WASH='#F0E9DB', SUNKEN='#E9E2D3', HOVER='#E8E0CE',
        PRESSED='#D9CCB3', SELECTED='#E4D8BB', DISABLED_BG='#EBE7DD',
        BORDER='#C8BEAC', BORDER_STRONG='#968972', INK='#2A2622', MUTED='#62594E', DISABLED_INK='#716B60',
        GOLD='#B8892E', GOLD_HOVER='#CA9C46', GOLD_LINE='#9B7130', GOLD_DEEP='#755319', GOLD_WASH='#F2E5C7',
        ON_ACCENT='#2A2622', TEAL='#2F7F86', TEAL_DEEP='#206A64', TEAL_WASH='#D9ECE7', RED='#B5452F',
        NIGHT='#252A27', NIGHT_LINE='#4B4B3B', NIGHT_INK='#F5EBD7', NIGHT_SELECT='#46665C'),
    'Arctic': dict(
        dark=False, avatar={'accent': '#7FC8FF', 'circuit': '#2F6FDB', 'shell': '#F2F6FA', 'trim': '#8FB3D9', 'dark': '#2B3644', 'barrel': '#1E2733', 'seams': '#6A7A8C', 'lens': '#7FC8FF', 'glow': '#4FA8F0', 'ink': '#26303C'},
        IVORY='#EEF2F6', PAPER='#FFFFFF', WASH='#E3E9F0', SUNKEN='#DCE3EB', HOVER='#D3DCE6',
        PRESSED='#C3CEDA', SELECTED='#CFE0F5', DISABLED_BG='#E6EBF0',
        BORDER='#B8C4D1', BORDER_STRONG='#7D8B9A', INK='#1B2430', MUTED='#556273', DISABLED_INK='#7A8796',
        GOLD='#2F6FDB', GOLD_HOVER='#4A86EA', GOLD_LINE='#2A5FB8', GOLD_DEEP='#1F4E9C', GOLD_WASH='#DCE8FA',
        ON_ACCENT='#FFFFFF', TEAL='#0F9AA8', TEAL_DEEP='#0B7783', TEAL_WASH='#D2EFF2', RED='#C8412F',
        NIGHT='#18202B', NIGHT_LINE='#34404F', NIGHT_INK='#E6EEF7', NIGHT_SELECT='#2C4A6B'),
    'Monochrome HUD': dict(
        dark=True, avatar={'accent': '#E8F4FF', 'circuit': '#7FD3FF', 'shell': '#D9DCDF', 'trim': '#2A2E32', 'dark': '#1C1F22', 'barrel': '#121416', 'seams': '#5A6066', 'lens': '#E8F4FF', 'glow': '#FFFFFF', 'ink': '#0E0F10'},
        IVORY='#0E0F10', PAPER='#16181A', WASH='#1C1F22', SUNKEN='#202326', HOVER='#2A2E32',
        PRESSED='#33383D', SELECTED='#2C3136', DISABLED_BG='#1A1C1E',
        BORDER='#3A3F44', BORDER_STRONG='#6B7278', INK='#E8EAEC', MUTED='#9AA1A7', DISABLED_INK='#5E656B',
        GOLD='#F2F2F2', GOLD_HOVER='#FFFFFF', GOLD_LINE='#BFC4C8', GOLD_DEEP='#D6D9DC', GOLD_WASH='#24282B',
        ON_ACCENT='#0E0F10', TEAL='#7FD3FF', TEAL_DEEP='#A9E2FF', TEAL_WASH='#1F3440', RED='#FF5A4E',
        NIGHT='#0A0B0C', NIGHT_LINE='#2E3236', NIGHT_INK='#E8EAEC', NIGHT_SELECT='#2F4A5A'),
    'Night City': dict(
        dark=True, avatar={'accent': '#00F0FF', 'circuit': '#FCEE0A', 'shell': '#3A3E48', 'trim': '#FCEE0A', 'dark': '#15171D', 'barrel': '#0D0F13', 'seams': '#555B6B', 'lens': '#00F0FF', 'glow': '#00D8E8', 'ink': '#050608'},
        IVORY='#0B0C10', PAPER='#12141A', WASH='#181B22', SUNKEN='#1D2029', HOVER='#262A35',
        PRESSED='#2F3441', SELECTED='#2D2C14', DISABLED_BG='#15171D',
        BORDER='#343947', BORDER_STRONG='#5C6375', INK='#EDEFF2', MUTED='#9BA1AE', DISABLED_INK='#5C6270',
        GOLD='#FCEE0A', GOLD_HOVER='#FFF64D', GOLD_LINE='#C9BD08', GOLD_DEEP='#FCEE0A', GOLD_WASH='#26240A',
        ON_ACCENT='#0B0C10', TEAL='#00F0FF', TEAL_DEEP='#5DF7FF', TEAL_WASH='#0E3236', RED='#FF3B5C',
        NIGHT='#07080B', NIGHT_LINE='#2A2E39', NIGHT_INK='#EDEFF2', NIGHT_SELECT='#1D4A50'),
    'Neon Noir': dict(
        dark=True, avatar={'accent': '#05D9E8', 'circuit': '#FF2A6D', 'shell': '#3A2E55', 'trim': '#FF2A6D', 'dark': '#140F21', 'barrel': '#0C0914', 'seams': '#5C4A85', 'lens': '#05D9E8', 'glow': '#05C4D2', 'ink': '#07050B'},
        IVORY='#0D0A14', PAPER='#151022', WASH='#1B1530', SUNKEN='#201936', HOVER='#2A2144',
        PRESSED='#342852', SELECTED='#3A1F3F', DISABLED_BG='#17121F',
        BORDER='#3A2F57', BORDER_STRONG='#6E5D99', INK='#F1ECFF', MUTED='#A99FC4', DISABLED_INK='#655B80',
        GOLD='#FF2A6D', GOLD_HOVER='#FF5C8F', GOLD_LINE='#D61F5A', GOLD_DEEP='#FF6B99', GOLD_WASH='#2B1024',
        ON_ACCENT='#0D0A14', TEAL='#05D9E8', TEAL_DEEP='#5FEFFA', TEAL_WASH='#0E2F3D', RED='#FF4D4D',
        NIGHT='#08060D', NIGHT_LINE='#2D2445', NIGHT_INK='#F1ECFF', NIGHT_SELECT='#3B2A5E'),
    'Terminal Green': dict(
        dark=True, avatar={'accent': '#00FF9C', 'circuit': '#00C97B', 'shell': '#1F3328', 'trim': '#00FF9C', 'dark': '#08100B', 'barrel': '#050A07', 'seams': '#2E5240', 'lens': '#00FF9C', 'glow': '#00E58C', 'ink': '#020503'},
        IVORY='#050A07', PAPER='#0A120D', WASH='#0E1812', SUNKEN='#111D16', HOVER='#17281E',
        PRESSED='#1E3326', SELECTED='#163222', DISABLED_BG='#0C140F',
        BORDER='#1F3A2A', BORDER_STRONG='#3F7556', INK='#C8FFDD', MUTED='#6FAF8A', DISABLED_INK='#3E6A50',
        GOLD='#00FF9C', GOLD_HOVER='#5CFFBF', GOLD_LINE='#00C97B', GOLD_DEEP='#3DFFAE', GOLD_WASH='#0B2A1C',
        ON_ACCENT='#03140B', TEAL='#E8FF5A', TEAL_DEEP='#F1FF8F', TEAL_WASH='#26300E', RED='#FF5F56',
        NIGHT='#030604', NIGHT_LINE='#1A3324', NIGHT_INK='#C8FFDD', NIGHT_SELECT='#1E4A32'),
}

current = DEFAULT


def names():
    return list(THEMES)


def resolve(name):
    return name if name in THEMES else DEFAULT


def use(name):
    global current
    current = resolve(name)
    theme = THEMES[current]
    for key in KEYS:
        setattr(tokens, key, theme[key])
    return theme


def avatar_colors(name=None):
    return dict(THEMES[resolve(name or current)]['avatar'])


def is_dark(name=None):
    return THEMES[resolve(name or current)]['dark']


def notebook_colors(name=None):
    """Use a dark reading surface with the current window theme's accents."""
    from .style import blend

    selected = resolve(name or current)
    if selected == DEFAULT:
        return {
            'surface': '#111925', 'paper': '#101722', 'ink': '#ECE7DD',
            'muted': '#A5BAD0', 'border': '#506981', 'raised': '#1B2A3B',
            'selection': '#29445D', 'accent': '#E5CB91', 'link': '#91E1E1',
            'sky': '#0B111E', 'cloud': '#12334D', 'violet': '#33203F',
        }
    theme = THEMES[selected]
    sky = blend('#050810', theme['NIGHT'], .5)
    paper = blend(sky, theme['NIGHT_INK'], .06)
    ink = theme['NIGHT_INK']
    accent = theme['GOLD'] if theme['dark'] else blend(theme['GOLD'], ink, .55)
    link = theme['TEAL_DEEP'] if theme['dark'] else blend(theme['TEAL'], ink, .67)
    return {
        'surface': blend(sky, theme['NIGHT_INK'], .08), 'paper': paper, 'ink': ink,
        'muted': blend(ink, paper, .29), 'border': blend(sky, ink, .34),
        'raised': blend(sky, ink, .13), 'selection': blend(sky, link, .25),
        'accent': accent, 'link': link, 'sky': sky,
        'cloud': blend(sky, link, .17), 'violet': blend(sky, accent, .13),
    }
