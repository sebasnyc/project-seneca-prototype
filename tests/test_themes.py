import unittest

from seneca_desktop.ui import style, themes, tokens


def luminance(hex_color):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class ThemeTests(unittest.TestCase):
    def tearDown(self):
        themes.use(themes.DEFAULT)

    def test_every_theme_defines_every_key(self):
        for name, theme in themes.THEMES.items():
            self.assertEqual(set(themes.KEYS) - set(theme), set(), name)
            self.assertEqual(set(theme['avatar']), {'accent', 'circuit', 'shell', 'trim', 'dark', 'barrel', 'seams', 'lens', 'glow', 'ink'}, name)
            for value in theme['avatar'].values():
                self.assertRegex(value, r'^#[0-9A-F]{6}$', name)

    def test_readable_contrast(self):
        pairs = [('INK', 'PAPER', 4.5), ('INK', 'IVORY', 4.5), ('MUTED', 'PAPER', 4.5),
                 ('ON_ACCENT', 'GOLD', 4.5), ('NIGHT_INK', 'NIGHT', 4.5), ('GOLD_DEEP', 'PAPER', 4.5),
                 ('INK', 'SELECTED', 4.5), ('TEAL', 'PAPER', 3)]
        for name, theme in themes.THEMES.items():
            for fg, bg, minimum in pairs:
                self.assertGreaterEqual(contrast(theme[fg], theme[bg]), minimum, f'{name}: {fg} on {bg}')

    def test_stylesheet_resolves_all_tokens(self):
        for name in themes.names():
            themes.use(name)
            sheet = style.stylesheet()
            self.assertNotIn('$', sheet, name)
            self.assertIn(tokens.GOLD, sheet)

    def test_notebook_contrast_in_each_window_theme(self):
        for name in themes.names():
            colors = themes.notebook_colors(name)
            for text, background in (('ink', 'paper'), ('muted', 'surface'), ('link', 'paper'),
                                      ('accent', 'paper'), ('ink', 'selection'), ('ink', 'raised')):
                with self.subTest(theme=name, text=text, background=background):
                    self.assertGreaterEqual(contrast(colors[text], colors[background]), 4.5)

    def test_unknown_theme_falls_back(self):
        self.assertEqual(themes.use('Nope') and themes.current, themes.DEFAULT)
        self.assertEqual(themes.avatar_colors('Nope'), themes.THEMES[themes.DEFAULT]['avatar'])

    def test_ivory_avatar_keeps_original_colors(self):
        colors = themes.avatar_colors(themes.DEFAULT)
        self.assertEqual((colors['shell'], colors['trim'], colors['ink']), ('#F9F2E2', '#D4B16B', '#383930'))

    def test_default_matches_original_ivory_palette(self):
        themes.use(themes.DEFAULT)
        self.assertEqual((tokens.IVORY, tokens.GOLD, tokens.INK), ('#F6F1E7', '#B8892E', '#2A2622'))


if __name__ == '__main__':
    unittest.main()
