"""BibTeX and RIS citation import helpers for SENECA desktop & student workflows."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(slots=True)
class CitationEntry:
    cite_key: str
    entry_type: str
    title: str
    authors: list[str] = field(default_factory=list)
    year: str = ""
    venue: str = ""
    doi: str = ""
    url: str = ""

    def short_label(self) -> str:
        first_author = self.authors[0].split(",")[0].strip() if self.authors else self.cite_key
        year = self.year or "n.d."
        return f"{first_author} ({year})"

    def to_markdown_ref(self) -> str:
        authors_str = "; ".join(self.authors) if self.authors else "Unknown"
        parts = [f"- **[{self.cite_key}]** {authors_str}"]
        if self.year:
            parts.append(f"({self.year}).")
        parts.append(f"*{self.title}*.")
        if self.venue:
            parts.append(f"{self.venue}.")
        if self.doi:
            parts.append(f"DOI: `{self.doi}`.")
        elif self.url:
            parts.append(self.url)
        return " ".join(parts)


_BIB_ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", re.IGNORECASE)
_SPACE_RE = re.compile(r"\s+")


def _clean_bib_value(raw: str) -> str:
    text = raw.strip()
    if (text.startswith("{") and text.endswith("}")) or (text.startswith('"') and text.endswith('"')):
        text = text[1:-1]
    text = text.replace("{", "").replace("}", "")
    return _SPACE_RE.sub(" ", text).strip()


def _parse_bib_fields(body: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    i = 0
    n = len(body)
    while i < n:
        while i < n and body[i] in " \t\r\n,":
            i += 1
        if i >= n:
            break
        eq = body.find("=", i)
        if eq == -1:
            break
        name = body[i:eq].strip().lower()
        i = eq + 1
        while i < n and body[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        if body[i] == "{":
            depth = 1
            start = i + 1
            i += 1
            while i < n and depth > 0:
                if body[i] == "{":
                    depth += 1
                elif body[i] == "}":
                    depth -= 1
                i += 1
            val = body[start : i - 1 if depth == 0 else i]
        elif body[i] == '"':
            start = i + 1
            i += 1
            while i < n and (body[i] != '"' or body[i - 1] == "\\"):
                i += 1
            val = body[start:i]
            if i < n and body[i] == '"':
                i += 1
        else:
            start = i
            while i < n and body[i] not in ",\r\n":
                i += 1
            val = body[start:i]
        if name:
            fields[name] = _clean_bib_value(val)
    return fields


def parse_bibtex(source: str) -> list[CitationEntry]:
    """Parse one or more BibTeX entries into structured CitationEntry objects."""
    entries: list[CitationEntry] = []
    pos = 0
    n = len(source)
    while pos < n:
        m = _BIB_ENTRY_RE.search(source, pos)
        if not m:
            break
        entry_type = m.group(1).lower()
        cite_key = m.group(2).strip()
        brace_open = source.find("{", m.start())
        depth = 0
        end = m.end()
        i = brace_open
        while i < n:
            ch = source[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
            i += 1
        body = source[m.end() : end]
        fields = _parse_bib_fields(body)
        authors = [a.strip() for a in re.split(r"\s+and\s+", fields.get("author", "")) if a.strip()]
        venue = fields.get("journal") or fields.get("booktitle") or fields.get("publisher") or ""
        entries.append(
            CitationEntry(
                cite_key=cite_key,
                entry_type=entry_type,
                title=fields.get("title", cite_key),
                authors=authors,
                year=fields.get("year", ""),
                venue=venue,
                doi=fields.get("doi", ""),
                url=fields.get("url", ""),
            )
        )
        pos = end + 1
    return entries


def parse_ris(source: str) -> list[CitationEntry]:
    """Parse RIS records into structured CitationEntry objects."""
    entries: list[CitationEntry] = []
    current: dict[str, list[str]] | None = None
    for raw_line in source.splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        m = re.match(r"^([A-Z0-9]{2})\s{1,2}-\s*(.*)$", line)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "TY":
            current = {"TY": [val]}
        elif tag == "ER":
            if current:
                entries.append(_ris_to_entry(current, len(entries) + 1))
                current = None
        elif current is not None:
            current.setdefault(tag, []).append(val)
    if current:
        entries.append(_ris_to_entry(current, len(entries) + 1))
    return entries


def _ris_to_entry(tags: dict[str, list[str]], index: int) -> CitationEntry:
    authors = tags.get("AU", []) or tags.get("A1", [])
    title = (tags.get("TI") or tags.get("T1") or [f"Reference {index}"])[0]
    py = (tags.get("PY") or tags.get("Y1") or [""])[0]
    year = py[:4] if len(py) >= 4 else py
    venue = (tags.get("JO") or tags.get("JF") or tags.get("T2") or [""])[0]
    doi = (tags.get("DO") or [""])[0]
    url = (tags.get("UR") or [""])[0]
    first_surname = re.sub(r"[^a-zA-Z0-9]", "", (authors[0].split(",")[0] if authors else "ref")).lower() or "ref"
    cite_key = (tags.get("ID") or [f"{first_surname}{year}"])[0]
    return CitationEntry(
        cite_key=cite_key,
        entry_type=(tags.get("TY") or ["GEN"])[0].lower(),
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        doi=doi,
        url=url,
    )


def format_citation_ref(entry: CitationEntry, style: str = "markdown") -> str:
    """Format a citation entry as a Markdown bibliography line or inline cite token."""
    if style == "inline":
        return f"[{entry.short_label()}]"
    return entry.to_markdown_ref()
