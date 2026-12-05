"""Offline equation rendering and native copy behavior. No remote model."""
import os,subprocess,sys,textwrap,unittest
from seneca_desktop.math_render import MathImages
from seneca_desktop.response_format import response_html

class MathRenderTests(unittest.TestCase):
    def test_supported_equations_are_real_bounded_images(self):
        images=MathImages()
        for text in [r'x^{2}',r'\frac{1}{2x}',r'\sqrt{x+1}',r'\boxed{x=6}']:
            self.assertIn('seneca-math:/',images.render(text))
        self.assertEqual(len(images.assets),4)
        self.assertTrue(all(not a.image.isNull() and a.width>0 and a.height>0 for a in images.assets.values()))
        before=images.bytes;images.render(r'x^{2}')
        self.assertEqual(images.bytes,before)
        self.assertGreater(images.assets['seneca-math:/2'].height,images.assets['seneca-math:/1'].height)

    def test_excessive_unknown_and_external_tex_do_not_allocate_images(self):
        images=MathImages()
        self.assertIsNone(images.render('x'*1201))
        self.assertIsNone(images.render(r'\hspace{100000}x'))
        self.assertIsNone(images.render(r'\input{/private.txt}'))
        self.assertEqual(images.bytes,0)
        limited=MathImages();limited.MAX_BYTES=1
        self.assertIsNone(limited.render('x'));self.assertEqual(limited.bytes,0)
        images.MAX_IMAGES=1
        self.assertIsNotNone(images.render('x'))
        self.assertIsNone(images.render('y'))
        images.clear();self.assertFalse(images.assets);self.assertEqual(images.bytes,0)

    def test_missing_renderer_or_font_cache_failure_uses_text_fallback(self):
        from unittest.mock import patch
        for error in [ImportError('fixture'),OSError('fixture')]:
            images=MathImages()
            with patch.object(images,'_prepare',side_effect=error):
                self.assertIsNone(images.render('x^{2}'))

    def test_plain_powers_are_detected_without_changing_code_or_currency(self):
        html=response_html('Write x^2, x^(n+1), and 2^10. Code: `x^2`. Costs $5 and $10.')
        self.assertIn('x²',html);self.assertIn('xⁿ⁺¹',html);self.assertIn('2¹⁰',html)
        self.assertIn('<code>x^2</code>',html)
        self.assertIn('$5 and $10',html)

    def test_native_images_alt_text_selection_and_new_chat(self):
        code=r"""
import faulthandler;faulthandler.dump_traceback_later(15,repeat=True)
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QTextFormat
from PySide6.QtCore import QUrl
from seneca_desktop.conversation_view import ConversationView
app=QApplication([])
v=ConversationView();v.append_message('SENECA',r'🙂 x^2 and $\frac{1}{2x}$.',True)
assert len(v.math_images.assets)==2
assert 'x²' in v.toPlainText() and '(1)/(2x)' in v.toPlainText()
v.selectAll();copied=v.createMimeDataFromSelection().text()
assert '🙂 x²' in copied and '(1)/(2x)' in copied and '\ufffc' not in copied,copied
assert v.loadResource(2,QUrl('seneca-math:/1')).isNull() is False
for url in ['file:///private.txt','https://example.invalid/pixel','seneca-math:/999']:
    assert v.loadResource(2,QUrl(url)) is None
block=v.document().begin();alts=[]
while block.isValid():
    it=block.begin()
    while not it.atEnd():
        f=it.fragment()
        if f.isValid() and f.charFormat().isImageFormat():
            alts.append(f.charFormat().property(QTextFormat.Property.ImageAltText))
        it+=1
    block=block.next()
assert 'x²' in alts
v.clear();assert v.toPlainText()=='' and not v.math_images.assets and v.math_images.bytes==0
assert v.loadResource(2,QUrl('seneca-math:/1')) is None
"""
        result=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':('cocoa' if sys.platform=='darwin' else 'offscreen')},capture_output=True,text=True,timeout=90 if sys.platform=='darwin' else 30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_chemistry_and_physics_render_to_images(self):
        images=MathImages()
        for expr in [r'\ce{2H2 + O2 -> 2H2O}', r'\ket{\psi}', r'i\hbar \pdv{\psi}{t}']:
            rendered=images.render(expr)
            self.assertIsNotNone(rendered, expr)
            self.assertIn('seneca-math:/', rendered)
