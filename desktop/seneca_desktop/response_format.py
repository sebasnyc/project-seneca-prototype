"""Local, inert Markdown presentation and readable STEM (math, chemistry, physics) formatting; original replies stay raw."""
from .ui import tokens

from html import escape
import re
import mistune
from mistune.plugins.table import table
from mistune.plugins.formatting import strikethrough
from pylatexenc.latex2text import LatexNodes2Text
from pylatexenc.latexwalker import get_default_latex_context_db
from pylatexenc.macrospec import MacroSpec

_SUPERS = str.maketrans('0123456789+-=()n', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ')
_SUBS = str.maketrans('0123456789+-=()', '₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎')

_STEM_ZERO_ARG = {
    'degree': '°',
    'Angstrom': 'Å',
    'AA': 'Å',
    'ohm': 'Ω',
    'rightleftharpoons': '⇌',
    'leftrightharpoons': '⇌',
    'hbar': 'ℏ',
}


def _chem_unicode(body):
    text = body.strip()
    text = text.replace('<=>', ' ⇌ ').replace('<->', ' ↔ ').replace('->', ' → ').replace('<-', ' ← ')
    text = re.sub(r'\s+\^\s+', ' ↑ ', text)
    text = re.sub(r'\s+v(?=\s|$)', ' ↓ ', text)
    text = re.sub(r'\s+\*\s+', '·', text)
    text = re.sub(r'\^\{([0-9+\-=()n]+)\}', lambda m: m[1].translate(_SUPERS), text)
    text = re.sub(r'\^([0-9]*[+-]|[0-9n])', lambda m: m[1].translate(_SUPERS), text)
    text = re.sub(r'([A-Za-z\])])(\d+)', lambda m: m[1] + m[2].translate(_SUBS), text)
    text = re.sub(r'_\{([0-9+\-=()]+)\}', lambda m: m[1].translate(_SUBS), text)
    return ' '.join(text.split())


def _unit_unicode(body):
    text = body.strip().replace('*', '·')
    text = re.sub(r'\^\{([0-9+\-=()]+)\}', lambda m: m[1].translate(_SUPERS), text)
    text = re.sub(r'\^(-?[0-9]+)', lambda m: m[1].translate(_SUPERS), text)
    return text


# This is a text conversion, not TeX execution. No command, file, URL or web
# renderer is involved. Unknown notation is retained rather than silently lost.
class _MathText(LatexNodes2Text):
    def macro_node_to_text(self, node):
        if node.macroname in {'left', 'right', 'bigl', 'bigr', 'displaystyle', 'textstyle'}:
            return ''
        if node.macroname in _STEM_ZERO_ARG:
            return _STEM_ZERO_ARG[node.macroname]
        args = node.nodeargd.argnlist if node.nodeargd else []
        if node.macroname in {'boxed', 'operatorname', 'mathrm', 'mathbf', 'mathit', 'text'}:
            if args and args[-1] is not None:
                return self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]]))
        if node.macroname == 'unit' and args and args[-1] is not None:
            return ' ' + _unit_unicode(self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]])))
        if node.macroname == 'ce' and args and args[-1] is not None:
            raw = getattr(args[-1], 'latex_verbatim', lambda: '')()
            inner = raw[1:-1] if raw.startswith('{') and raw.endswith('}') else self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]]))
            return _chem_unicode(inner)
        if node.macroname == 'pu' and args and args[-1] is not None:
            raw = getattr(args[-1], 'latex_verbatim', lambda: '')()
            inner = raw[1:-1] if raw.startswith('{') and raw.endswith('}') else self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]]))
            return _unit_unicode(inner)
        if node.macroname == 'ket' and args and args[-1] is not None:
            return '|' + self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]])) + '⟩'
        if node.macroname == 'bra' and args and args[-1] is not None:
            return '⟨' + self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]])) + '|'
        if node.macroname == 'braket' and args and args[-1] is not None:
            return '⟨' + self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]])) + '⟩'
        if node.macroname in {'vec', 'hat', 'bar', 'dot', 'ddot', 'overline'} and args and args[-1] is not None:
            comb = {'vec': '\u20d7', 'hat': '\u0302', 'bar': '\u0304', 'overline': '\u0304', 'dot': '\u0307', 'ddot': '\u0308'}[node.macroname]
            val = self.nodelist_to_text(getattr(args[-1], "nodelist", [args[-1]]))
            return (val[0] + comb + val[1:]) if val else ''
        if node.macroname in {'dv', 'pdv'} and len(args) >= 2 and all(arg is not None for arg in args[-2:]):
            a, b = (self.nodelist_to_text(getattr(arg, "nodelist", [arg])) for arg in args[-2:])
            sym = '∂' if node.macroname == 'pdv' else 'd'
            return f'({sym}{a})/({sym}{b})'
        if node.macroname in {'frac', 'dfrac', 'tfrac'}:
            if len(args) >= 2 and all(arg is not None for arg in args[-2:]):
                a, b = (self.nodelist_to_text(getattr(arg, "nodelist", [arg])) for arg in args[-2:])
                return '(' + a + ')/(' + b + ')'
        if self.latex_context.get_macro_spec(node.macroname) is None:
            return node.latex_verbatim()
        return super().macro_node_to_text(node)


def math_text(source):
    if len(source) > 6000:
        return source
    try:
        context = get_default_latex_context_db()
        context.add_context_category('seneca-readable', macros=[
            MacroSpec(name, '{{') for name in ('dfrac', 'tfrac', 'dv', 'pdv')
        ] + [MacroSpec(name, '{') for name in (
            'boxed', 'operatorname', 'mathrm', 'mathbf', 'mathit', 'text',
            'ce', 'pu', 'ket', 'bra', 'braket', 'unit', 'vec', 'hat', 'bar', 'dot', 'ddot', 'overline',
        )] + [MacroSpec(name, '') for name in _STEM_ZERO_ARG], prepend=True)
        text = _MathText(keep_braced_groups=True, keep_braced_groups_minlen=1).latex_to_text(source, latex_context=context)
        text = re.sub(r'\^\{([0-9+\-=()n]+)\}', lambda m: m[1].translate(_SUPERS), text)
        text = re.sub(r'\^([0-9n])', lambda m: m[1].translate(_SUPERS), text)
        text = re.sub(r'_\{([0-9+\-=()]+)\}', lambda m: m[1].translate(_SUBS), text)
        return text.strip()
    except (ValueError, TypeError, RecursionError, IndexError):
        return source


def _math_html(text):
    return f'<span style="color:{tokens.CHAT_ACCENT};font-size:{tokens.SECTION}px">' + escape(math_text(text)) + '</span>'


_BARE_POWER = re.compile(r'(?<![\w\\])(?P<base>[A-Za-z][A-Za-z0-9]*|[0-9]+(?:\.[0-9]+)?|\([^()\n]{1,40}\))\^(?P<power>\{[^{}\n]{1,80}\}|\([^()\n]{1,80}\)|[+-]?[0-9]+|[A-Za-z])(?![A-Za-z0-9])')


class _Renderer(mistune.HTMLRenderer):
    def __init__(self, math_renderer=None, **kwargs):
        super().__init__(**kwargs)
        self.math_count = 0
        self.math_renderer = math_renderer

    def text(self, text):
        result = []
        last = 0
        for match in _BARE_POWER.finditer(text):
            result.append(super().text(text[last:match.start()]))
            power = match['power']
            if power.startswith('('):
                power = '{' + power[1:-1] + '}'
            elif not power.startswith('{'):
                power = '{' + power + '}'
            result.append(self.math(match['base'] + '^' + power))
            last = match.end()
        result.append(super().text(text[last:]))
        return ''.join(result)

    def math(self, text):
        self.math_count += 1
        # Avoid thousands of full TeX parses on the GUI thread. Longer math
        # remains visible as escaped source rather than being truncated.
        if self.math_count > 128:
            return escape(text)
        if self.math_renderer is not None:
            rendered = self.math_renderer(text)
            if rendered is not None:
                return rendered
        return _math_html(text)

    def link(self, text, url, title=None):
        # URLs stay selectable text. Model output cannot initiate navigation.
        return text + ' (' + escape(url) + ')'

    def image(self, text, url, title=None):
        # Never fetch remote images or local paths from a model response.
        return '[Image: ' + text + ']' if text else '[Image omitted]'

    def block_code(self, code, info=None):
        if info and info.strip().lower() in {'math', 'latex', 'tex'}:
            return '<p>' + self.math(code) + '</p>\n'
        return super().block_code(code, info)


def _math_plugin(md):
    def inline(kind, group):
        def parse(parser, match, state):
            state.append_token({'type': kind, 'raw': match.group(group)})
            return match.end()
        return parse

    def block(parser, match, state):
        state.append_token({'type': 'block_math', 'raw': match.group('display_body')})
        return match.end() + 1

    md.block.register('block_math', r'^ {0,3}\$\$[ \t]*\n(?P<display_body>[\s\S]+?)\n {0,3}\$\$[ \t]*$', block, before='list')
    for name, pattern, group in [
        ('double_math', r'\$\$(?P<double_body>[\s\S]+?)\$\$', 'double_body'),
        ('bracket_math', r'\\\[(?P<bracket_body>[\s\S]+?)\\\]', 'bracket_body'),
        ('paren_math', r'\\\((?P<paren_body>[\s\S]+?)\\\)', 'paren_body'),
        ('dollar_math', r'(?<![\\\w$])\$(?![\s$])(?P<dollar_body>[^$\n]+?)(?<!\s)\$(?![\d$])', 'dollar_body'),
        ('stem_macro', r'(?P<stem_body>\\(?:ce|pu)\{[^{}\n]+\})', 'stem_body'),
    ]:
        md.inline.register(name, pattern, inline('inline_math', group), before='escape')
    md.renderer.register('inline_math', lambda renderer, text: renderer.math(text))
    md.renderer.register('block_math', lambda renderer, text: '<p>' + renderer.math(text) + '</p>\n')


def response_html(text, math_renderer=None):
    renderer = _Renderer(math_renderer=math_renderer, escape=True, allow_harmful_protocols=False)
    markdown = mistune.create_markdown(renderer=renderer, plugins=[_math_plugin, table, strikethrough])
    try:
        return markdown(text)
    except (ValueError, TypeError, RecursionError):
        return '<p>' + escape(text).replace('\n', '<br>') + '</p>'


def stem_rich_html(text):
    """Render Markdown + math/chemistry/physics into rich Qt HTML with HTML sub/sup for arbitrary scripts."""
    html = response_html(text)
    html = re.sub(r'\^\{([^{}]+)\}', r'<sup>\1</sup>', html)
    html = re.sub(r'_\{([^{}]+)\}', r'<sub>\1</sub>', html)
    return html
