"""Formatting uses local text conversion; never invokes TeX or fetches assets."""
import unittest
from seneca_desktop.response_format import response_html,math_text

class ResponseFormatTests(unittest.TestCase):
    def test_markdown_and_math_delimiters_are_presentation_only(self):
        text=r'**Answer:** $$x = \frac{12}{2} = 6$$. Then \(x^{2}\) and $\alpha \leq \beta$.'
        rendered=response_html(text)
        self.assertIn('<strong>Answer:</strong>',rendered)
        self.assertIn('(12)/(2)',rendered);self.assertIn('x²',rendered)
        self.assertIn('α',rendered);self.assertIn('β',rendered)
        for marker in ['$$',r'\(',r'\)',r'\frac',r'\alpha']:self.assertNotIn(marker,rendered)

    def test_multiline_display_brackets_and_nested_fractions_keep_structure(self):
        self.assertIn('√(x+1)',response_html('\\[\\sqrt{x+1}\\]'))
        self.assertIn('(1)/(2x)',response_html('$$\n\\frac{1}{2x}\n$$'))
        self.assertEqual(math_text(r'\frac{1}{\frac{a+b}{c}}'),'(1)/((a+b)/(c))')
        self.assertEqual(math_text('x^{n+1}'),'xⁿ⁺¹')
        self.assertIn('^{a+b}',math_text('x^{a+b}'))
        self.assertEqual(math_text(r'\boxed{x=6}'),'x=6')
        self.assertEqual(math_text(r'\left(\dfrac{1}{2x}\right)'), '((1)/(2x))')
        self.assertEqual(math_text(r'\tfrac{1}{2}'), '(1)/(2)')
        self.assertEqual(math_text(r'\frac12'), '(1)/(2)')

    def test_code_and_currency_are_not_stripped(self):
        for text in ['Costs $5 and $10.',r'An escaped \$5 price']:
            self.assertIn('$5',response_html(text))
        self.assertIn('<code>$x$</code>',response_html('Use `$x$` in source.'))
        rendered=response_html('~~~python\nprice = "$5"\nformula = "$$x$$"\n~~~')
        self.assertIn('$$x$$',rendered);self.assertIn('$5',rendered)

    def test_html_images_links_and_unknown_notation_stay_inert(self):
        rendered=response_html('<script>alert(1)</script>\n\n![photo](file:///private.txt)\n\n[link](https://example.invalid)')
        self.assertNotIn('<script>',rendered);self.assertNotIn('<img',rendered);self.assertNotIn('<a ',rendered)
        self.assertIn('https://example.invalid',rendered)
        self.assertIn(r'\unknowncommand',math_text(r'\unknowncommand{x}'))
        source='x'*6001;self.assertEqual(math_text(source),source)
        self.assertIn('last',response_html('$x$ '*150+'last'))

    def test_chemistry_and_physics_notation(self):
        from seneca_desktop.response_format import stem_rich_html
        chem = response_html(r'Reaction: \ce{2H2 + O2 -> 2H2O} and \ce{SO4^2-}')
        self.assertIn('2H₂ + O₂ → 2H₂O', chem)
        self.assertIn('SO₄²⁻', chem)
        self.assertNotIn(r'\ce{', chem)
        phys = math_text(r'\ket{\psi}, \hbar \dv{x}{t}, \pu{9.8 m/s^2}')
        self.assertIn('|ψ⟩', phys)
        self.assertIn('ℏ', phys)
        self.assertIn('9.8 m/s²', phys)
        rich = stem_rich_html(r'$E = mc^{2} + x^{a+b}$')
        self.assertIn('<sup>a+b</sup>', rich)
