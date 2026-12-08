"""Size the local tutor and textbook retrieval to this computer.

Reads only total memory and logical CPU count: no device names, serials or GPU probing.
"""
from dataclasses import dataclass
import os
import sys

GIB = 1024 ** 3


@dataclass(frozen=True)
class Tier:
    name: str
    label: str
    model: str
    pack_excerpts: int
    excerpt_chars: int
    note: str


TIERS = (
    Tier('cloud', 'Cloud recommended', '', 2, 900,
         'Too little memory or too few CPU cores for a local model to run smoothly. Use a cloud or school connection; textbook packs still work.'),
    Tier('small', 'Small local model', 'qwen2.5:3b', 2, 1000,
         'A 4-bit 3B model needs about 3 GB. Keep a browser open beside it, not a game.'),
    Tier('medium', 'Medium local model', 'qwen2.5:7b', 3, 1200,
         'A 4-bit 7B model needs about 6 GB and answers noticeably better.'),
    Tier('large', 'Large local model', 'qwen2.5:14b', 4, 1400,
         'A 4-bit 14B model needs about 10 GB. Close heavy apps while studying.'),
)
BY_NAME = {t.name: t for t in TIERS}


def total_memory():
    """Installed memory in bytes, or None when the platform will not say."""
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes

        class Status(ctypes.Structure):
            _fields_ = [('length', wintypes.DWORD), ('load', wintypes.DWORD),
                        ('total', ctypes.c_ulonglong), ('avail', ctypes.c_ulonglong),
                        ('page_total', ctypes.c_ulonglong), ('page_avail', ctypes.c_ulonglong),
                        ('virtual_total', ctypes.c_ulonglong), ('virtual_avail', ctypes.c_ulonglong),
                        ('extended', ctypes.c_ulonglong)]

        status = Status()
        status.length = ctypes.sizeof(Status)
        return int(status.total) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
    try:
        value = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
    except (AttributeError, ValueError, OSError):
        return None
    return value if value > 0 else None


def recommend(memory, cpus):
    """Pick a tier from memory bytes and logical CPUs; unknown memory is treated as small."""
    if memory is None:
        index = 1
    else:
        gib = memory / GIB
        index = 0 if gib < 6 else 1 if gib < 12 else 2 if gib < 24 else 3
    if cpus is not None and cpus < 4 and index > 0:
        index -= 1
    return TIERS[index]


def detect():
    return recommend(total_memory(), os.cpu_count())


def summary(tier, memory=None, cpus=None):
    size = (f'{memory / GIB:.0f} GB memory · ' if memory else '') + (f'{cpus} CPU cores · ' if cpus else '')
    model = f'Suggested model: {tier.model}. ' if tier.model else ''
    return f'{size}{tier.label}. {model}{tier.note}'
