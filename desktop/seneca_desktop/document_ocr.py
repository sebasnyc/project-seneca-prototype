"""OCR for explicitly selected local PDF pages and slide images."""
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile
from io import BytesIO

from .document_core import MAX_FILE, MAX_TEXT, extract_document
from .tool_files import identity, parent_guard, regular, selected_path
from .workspace_core import key


def recognize(image, program):
    from PySide6.QtCore import QBuffer,QByteArray,QIODevice,Qt,QSize
    if image.isNull():
        return ''
    if image.width()>2300 or image.height()>2300:
        image=image.scaled(QSize(2300,2300),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
    raw=QByteArray()
    buffer=QBuffer(raw)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer,'PNG'):
        return ''
    opts={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
    result=subprocess.run([program,'stdin','stdout','--psm','6'],input=bytes(raw),stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL,timeout=12,check=False,**opts)
    if result.returncode:
        raise ValueError('Tesseract could not read the selected page. Check the local executable and language files.')
    if len(result.stdout)>160000:
        raise ValueError('One OCR page contains too much text.')
    return result.stdout.decode('utf-8',errors='replace').strip()


def pdf_scan(raw, first, last, program):
    from PySide6.QtCore import QByteArray,QBuffer,QIODevice,QSize
    from PySide6.QtPdf import QPdfDocument
    buffer=QBuffer()
    buffer.setData(QByteArray(raw))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    doc=QPdfDocument()
    doc.load(buffer)
    if doc.status()!=QPdfDocument.Status.Ready:
        raise ValueError('This PDF could not be opened for OCR.')
    total=doc.pageCount()
    if first>total:
        raise ValueError('The first page is outside this PDF.')
    pages=[]
    for number in range(first,min(last,total)+1):
        page=number-1
        layout=doc.pagePointSize(page)
        if not layout.isValid() or min(layout.width(),layout.height())<1:
            raise ValueError('One PDF page has invalid dimensions.')
        zoom=2000/max(layout.width(),layout.height())
        pixels=QSize(max(1,round(layout.width()*zoom)),max(1,round(layout.height()*zoom)))
        selectable=doc.getAllText(page).text().strip()
        body=selectable or recognize(doc.render(page,pixels),program)
        pages.append({'number':number,'label':f'PDF page {number}'+(' · OCR' if not selectable else ''),'text':body})
    doc.close()
    return total,pages


def slide_scan(raw, base, program):
    from defusedxml.ElementTree import fromstring
    from PySide6.QtCore import QByteArray,QBuffer,QIODevice
    from PySide6.QtGui import QImageReader
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        def xml(member):
            info=archive.getinfo(member)
            if info.file_size>2*1024*1024:
                raise ValueError('The slide metadata is too large.')
            return fromstring(archive.read(info))

        order=xml('ppt/presentation.xml')
        relations={r.attrib.get('Id'):r.attrib.get('Target','') for r in xml('ppt/_rels/presentation.xml.rels')
                   if r.attrib.get('TargetMode')!='External'}
        slides=[]
        for node in order.iter():
            if node.tag.endswith('}sldId'):
                slides.append(next((v for k,v in node.attrib.items() if k.endswith('}id')),None))
        for page in base['pages']:
            link=relations.get(slides[page['number']-1],'')
            member=link.lstrip('/') if link.startswith('/ppt/') else 'ppt/'+link
            if not re.fullmatch(r'ppt/slides/slide[1-9][0-9]*\.xml',member):
                raise ValueError('Slide order could not be verified for OCR.')
            rels='ppt/slides/_rels/'+PurePosixPath(member).name+'.rels'
            if rels not in archive.namelist():
                continue
            images={r.attrib.get('Id'):r.attrib.get('Target','') for r in xml(rels) if r.attrib.get('TargetMode')!='External'}
            embeds=list(dict.fromkeys(v for node in xml(member).iter() if node.tag.endswith('}blip')
                                      for k,v in node.attrib.items() if k.endswith('}embed')))
            contents=[]
            for relation in embeds[:5]:
                target=images.get(relation,'')
                if target.startswith('../media/'):
                    target='ppt/'+target[3:]
                elif target.startswith('/ppt/media/'):
                    target=target[1:]
                if not re.fullmatch(r'ppt/media/[\w.-]+\.(?:png|jpe?g)',target,re.I):
                    continue
                info=archive.getinfo(target)
                if info.file_size>12*1024*1024:
                    raise ValueError('Choose slides with images smaller than 12 MiB.')
                buffer=QBuffer()
                buffer.setData(QByteArray(archive.read(info)))
                buffer.open(QIODevice.OpenModeFlag.ReadOnly)
                image=QImageReader(buffer)
                size=image.size()
                if 0<size.width()*size.height()<=18_000_000:
                    contents.append(recognize(image.read(),program))
            if any(contents):
                page['text']='\n'.join(part for part in [page['text']]+contents if part.strip())
                page['label']+=' · includes OCR'
    return base


def extract_ocr(value, first, last, expected, program):
    if type(first) is not int or type(last) is not int or not 1<=first<=last<first+8:
        raise ValueError('Choose at most 8 pages or slides per OCR batch.')
    if Path(program).name.casefold() not in {'tesseract','tesseract.exe'} or not Path(program).is_absolute():
        raise ValueError('Choose the path to a local Tesseract executable.')
    path=selected_path(value,extensions={'.pdf','.pptx'})
    with parent_guard(path) as parent:
        with os.fdopen(parent.read_fd(path.name),'rb') as f:
            before=os.fstat(f.fileno())
            regular(before)
            if identity(before)!=tuple(expected) or not 0<before.st_size<=MAX_FILE:
                raise ValueError('The file changed after selection. Choose it again.')
            raw=f.read(MAX_FILE+1)
            if len(raw)>MAX_FILE or identity(os.fstat(f.fileno()))!=identity(before):
                raise ValueError('The file changed while reading.')
    if path.suffix.casefold()=='.pdf':
        total,pages=pdf_scan(raw,first,last,program)
        result={'id':key(),'name':path.name,'kind':'pdf','sha256':hashlib.sha256(raw).hexdigest(),'total_pages':total,'pages':pages}
    else:
        base = extract_document(value,first,last,expected,allow_empty=True)
        if base['sha256']!=hashlib.sha256(raw).hexdigest():
            raise ValueError('The selected slides changed. Choose the file again.')
        result=slide_scan(raw,base,program)
    size=sum(len(p['text']) for p in result['pages'])
    if size>MAX_TEXT:
        raise ValueError('The scanned selection exceeds the 500,000-character limit.')
    if not size:
        raise ValueError('No text could be read from these pages or slide images.')
    return result


def ocr_worker(path,first,last,expected,program,result):
    from PySide6.QtGui import QGuiApplication
    app=QGuiApplication([])
    try:
        result.put({'ok':True,'document':extract_ocr(path,first,last,expected,program)})
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        result.put({'ok':False,'error':str(error)[:300] if type(error) is ValueError else 'Local OCR did not complete. Check the executable or choose fewer pages.'})
    except Exception:
        result.put({'ok':False,'error':'The selected material could not be decoded for local OCR.'})
