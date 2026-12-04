import io,json,tempfile,unittest,zipfile
from pathlib import Path
from seneca_desktop.document_core import inspect_document,extract_document,retrieve,context,citation_check
from seneca_desktop.tutor_core import Conversation


def pdf_fixture(texts):
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',None]
    kids=[]
    for text in texts:
        index=len(objects)+1;kids.append(f'{index} 0 R')
        stream=f'BT /F1 12 Tf 72 720 Td ({text}) Tj ET'.encode()
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> /Contents {index+1} 0 R >>'.encode())
        objects.append(b'<< /Length '+str(len(stream)).encode()+b' >>\nstream\n'+stream+b'\nendstream')
    objects[1]=('<< /Type /Pages /Count '+str(len(texts))+' /Kids ['+' '.join(kids)+'] >>').encode()
    result=bytearray(b'%PDF-1.4\n');offsets=[0]
    for index,obj in enumerate(objects,1):offsets.append(len(result));result.extend(f'{index} 0 obj\n'.encode()+obj+b'\nendobj\n')
    start=len(result);result.extend(f'xref\n0 {len(objects)+1}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:result.extend(f'{offset:010d} 00000 n \n'.encode())
    result.extend(f'trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF'.encode());return bytes(result)


class DocumentTests(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def read(self,path,first=1,last=20):
        value,identity=inspect_document(str(path));return extract_document(value,first,last,identity)
    def test_actual_pdf_pages_and_grounded_excerpts_keep_prompt_original(self):
        path=self.root/'Biology.pdf';path.write_bytes(pdf_fixture(['Mitosis produces two daughter cells.','Meiosis produces four cells.']))
        doc=self.read(path,2,2);self.assertEqual(doc['pages'][0]['number'],2);self.assertIn('four cells',doc['pages'][0]['text'])
        excerpts=retrieve([doc],[doc['id']],'How many cells does meiosis produce?');self.assertTrue(excerpts)
        marker=excerpts[0].citation;known,unknown=citation_check('Four cells ['+marker+'] [D12345678 p.99]',excerpts)
        self.assertEqual(known,[marker]);self.assertEqual(unknown,['D12345678 p.99'])
        c=Conversation();turn=c.prepare('How many cells?','Explain',context(excerpts),len(excerpts));c.begin(turn);c.complete(turn.token,'Four.')
        self.assertEqual(c.messages[0]['content'],'How many cells?');self.assertIn('quoted-source',turn.messages[-2]['content']);self.assertEqual(turn.source_count,1)
    def test_slides_follow_presentation_order_not_filenames(self):
        path=self.root/'Slides.pptx'
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('ppt/presentation.xml','<p:presentation xmlns:p="p" xmlns:r="r"><p:sldIdLst><p:sldId r:id="B"/><p:sldId r:id="A"/></p:sldIdLst></p:presentation>')
            z.writestr('ppt/_rels/presentation.xml.rels','<Relationships><Relationship Id="A" Target="slides/slide1.xml"/><Relationship Id="B" Target="slides/slide2.xml"/></Relationships>')
            z.writestr('ppt/slides/slide1.xml','<root xmlns:a="a"><a:t>Second in presentation</a:t></root>')
            z.writestr('ppt/slides/slide2.xml','<root xmlns:a="a"><a:t>First in presentation</a:t></root>')
        doc=self.read(path);self.assertEqual(doc['pages'][0]['text'],'First in presentation');self.assertEqual(doc['pages'][0]['number'],1)
    def test_changed_files_ranges_and_external_entities_are_rejected(self):
        path=self.root/'notes.md';path.write_text('Original text');value,identity=inspect_document(str(path));path.write_text('Changed text')
        with self.assertRaises(ValueError):extract_document(value,1,20,identity)
        with self.assertRaises(ValueError):self.read(path,1,60)
        path=self.root/'unsafe.pptx'
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('ppt/presentation.xml','<!DOCTYPE x [<!ENTITY secret SYSTEM "file:///etc/passwd">]><root>&secret;</root>')
            z.writestr('ppt/_rels/presentation.xml.rels','<Relationships/>')
        from defusedxml.common import DefusedXmlException
        with self.assertRaises(DefusedXmlException):self.read(path)
        link=self.root/'linked.md'
        try:link.symlink_to(self.root/'notes.md')
        except OSError:return
        with self.assertRaises(ValueError):inspect_document(str(link))
