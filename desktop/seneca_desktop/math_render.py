"""Bounded, offline equation images for the native text document."""
from dataclasses import dataclass
from html import escape
import math
import os
import re
import tempfile
import sys
from pathlib import Path
from PySide6.QtGui import QImage

# The only on-disk renderer data is a temporary font cache, never equations,
# response text or images. No pyplot, GUI backend, TeX binary or shell is used.
_font_cache=None

@dataclass
class MathAsset:
    image: QImage
    text: str
    width: int
    height: int


def _normalize_mathtext(source):
    tex = re.sub(r'\\boxed\b', r'\\mathdefault', source)
    tex = re.sub(r'\\(?:tfrac|frac)\b', r'\\dfrac', tex)
    tex = re.sub(r'\\(?:displaystyle|textstyle)\b', '', tex)
    tex = re.sub(r'\\text\{([^{}]+)\}', r'\\mathrm{\1}', tex)
    tex = re.sub(r'\\degree\b', r'^{\\circ}', tex)
    tex = re.sub(r'\\(?:Angstrom|AA)\b', r'\\mathrm{A}', tex)
    tex = re.sub(r'\\unit\{([^{}]+)\}', r'\\,\\mathrm{\1}', tex)
    tex = re.sub(r'\\ket\{([^{}]+)\}', r'\\left|\1\\right\\rangle', tex)
    tex = re.sub(r'\\bra\{([^{}]+)\}', r'\\left\\langle \1\\right|', tex)
    tex = re.sub(r'\\braket\{([^{}]+)\}', r'\\left\\langle \1\\right\\rangle', tex)
    tex = re.sub(r'\\dv\{([^{}]+)\}\{([^{}]+)\}', r'\\dfrac{\\mathrm{d}\1}{\\mathrm{d}\2}', tex)
    tex = re.sub(r'\\pdv\{([^{}]+)\}\{([^{}]+)\}', r'\\dfrac{\\partial \1}{\\partial \2}', tex)

    def _expand_ce(m):
        body = m.group(1).strip()
        body = body.replace('<=>', r' \leftrightarrow ').replace('<->', r' \leftrightarrow ')
        body = body.replace('->', r' \rightarrow ').replace('<-', r' \leftarrow ')
        body = re.sub(r'\s+\*\s+', r' \\cdot ', body)
        body = re.sub(r'\^(\d*[+-])', r'^{\1}', body)
        body = re.sub(r'([A-Za-z\])])(\d+)', r'\1_{\2}', body)
        return re.sub(r'(?<![A-Za-z])([A-Z][a-z]?)', r'\\mathrm{\1}', body)

    tex = re.sub(r'\\ce\{([^{}]+)\}', _expand_ce, tex)
    tex = re.sub(r'\\pu\{([^{}]+)\}', lambda m: r'\mathrm{' + m.group(1).replace('*', r' \cdot ') + '}', tex)
    return tex


class MathImages:
    MAX_IMAGES=200
    MAX_BYTES=16*1024*1024
    MAX_WIDTH=1536
    MAX_HEIGHT=512

    def __init__(self,foreground=(255,223,158)):
        self.foreground=foreground
        self.assets={};self.expressions={};self.bytes=0
        self._vector=None;self._raster=None;self._font=None

    def _prepare(self):
        global _font_cache
        if self._vector is not None:return
        if _font_cache is None:
            _font_cache=tempfile.TemporaryDirectory(prefix='seneca-math-fonts-')
            if sys.platform=='darwin':
                # Math uses the bundled DejaVu fonts. A relocatable inventory
                # avoids macOS's slow system-wide font scan on every launch.
                for cache in (Path(__file__).parent/'assets').glob('math-fontlist-v*.json'):
                    (Path(_font_cache.name)/cache.name).write_bytes(cache.read_bytes())
        os.environ['MPLCONFIGDIR']=_font_cache.name
        from matplotlib.mathtext import MathTextParser
        from matplotlib.font_manager import FontProperties
        vector=MathTextParser('path');raster=MathTextParser('agg')
        font=FontProperties(size=17,math_fontfamily='dejavuserif')
        self._vector,self._raster,self._font=vector,raster,font

    def render(self,source):
        if len(source)>1200:return None
        key=self.expressions.get(source)
        if key is None:
            if len(self.assets)>=self.MAX_IMAGES or self.bytes>=self.MAX_BYTES:return None
            try:
                self._prepare()
                # Cosmetic TeX wrappers unsupported by MathText do not change
                # the expression. Other unsupported notation uses text fallback.
                tex = _normalize_mathtext(source)
                vector=self._vector.parse('$'+tex+'$',dpi=144,prop=self._font)
                if not all(math.isfinite(v) for v in [vector.width,vector.height]):return None
                if not 0<vector.width<=self.MAX_WIDTH or not 0<vector.height<=self.MAX_HEIGHT:return None
                import numpy as np
                raster=self._raster.parse('$'+tex+'$',dpi=144,prop=self._font)
                alpha=np.asarray(raster.image)
                height,width=alpha.shape
                needed=width*height*4
                if width>self.MAX_WIDTH or height>self.MAX_HEIGHT or self.bytes+needed>self.MAX_BYTES:return None
                rgba=np.empty((height,width,4),dtype=np.uint8)
                rgba[:,:,:3]=self.foreground;rgba[:,:,3]=alpha
                image=QImage(rgba.data,width,height,width*4,QImage.Format.Format_RGBA8888).copy()
                if image.isNull():return None
                from .response_format import math_text
                key='seneca-math:/'+str(len(self.assets)+1)
                self.assets[key]=MathAsset(image,math_text(source),max(1,math.ceil(width/2)),max(1,math.ceil(height/2)))
                self.expressions[source]=key;self.bytes+=needed
            except (ValueError,TypeError,RuntimeError,RecursionError,OverflowError,ImportError,OSError):
                return None
        asset=self.assets[key]
        return '<img src="'+key+'" alt="'+escape(asset.text,quote=True)+'" width="'+str(asset.width)+'" height="'+str(asset.height)+'" align="middle">'

    def clear(self):
        self.assets.clear();self.expressions.clear();self.bytes=0
