"""Verify exact quotes locally against the passages supplied with one request."""

from dataclasses import dataclass
import re

SOURCE_LABEL = r'(?:[ST][1-9][0-9]*|D[0-9a-f]{8}) p\.[1-9][0-9]*'
FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,}|\$\$)')
CITATION = re.compile(r'\[(' + SOURCE_LABEL + r')\]')
QUOTE = re.compile(r'^Source:\s*\[(' + SOURCE_LABEL + r')\]\s*(?:"([^"\n]{1,400})"|“([^”\n]{1,400})”)\s*$', re.M)
COVERAGE_INSTRUCTIONS = (
    'Put each materials-based claim in its own paragraph. After the claim, add a line in this exact format: '
    'Source: [supplied source ID] “exact words from that excerpt”. Keep the quote short and verbatim. '
    'If a claim goes beyond the excerpts, label it "Not in your sources". '
)


@dataclass(frozen=True)
class Evidence:
    citation: str
    status: str
    passage: str



def source_paragraphs(answer):
    lines = []
    fence = None
    for line in answer.splitlines(keepends=True):
        marker = FENCE.match(line)
        if marker:
            token = marker.group(1)
            if fence is None and not (token == '$$' and line.strip().endswith('$$') and line.strip() != '$$'):
                fence = token
            elif fence and token[0] == fence[0] and len(token) >= len(fence) and line.strip() == token:
                fence = None
        if not line.strip() and not fence and lines:
            yield ''.join(lines)
            lines = []
        elif line.strip() or lines:
            lines.append(line)
    if lines:
        yield ''.join(lines)


def reply_evidence(answer, excerpts):
    """Return each response paragraph and its exact quote checks, without inferring entailment."""
    by_id = {}
    for excerpt in excerpts:
        by_id.setdefault(excerpt.citation, []).append(excerpt.text)
    paragraphs = []
    for block in source_paragraphs(answer):
        if paragraphs and not QUOTE.sub('', block).strip():
            paragraphs[-1] += '\n' + block
        else:
            paragraphs.append(block)
    for block in paragraphs:
        if FENCE.match(block):
            yield block.strip(), []
            continue
        quotes = list(QUOTE.finditer(block))
        body = QUOTE.sub('', block).strip()
        checks = []
        for quote in quotes:
            citation, straight, curly = quote.groups()
            claimed = straight or curly
            words = claimed.split()
            pattern = re.compile(r'\s+'.join(re.escape(word) for word in words)) if words else None
            match = next((hit for excerpt in by_id.get(citation, ()) if pattern
                          and (hit := pattern.search(excerpt))), None)
            status = ('Quote found' if match else 'Quote could not be verified' if citation in by_id
                      else 'Not in your sources')
            checks.append(Evidence(citation, status, match.group() if match else f'Model quoted: {claimed}'))
        checked = {check.citation for check in checks}
        for citation in dict.fromkeys(CITATION.findall(body)):
            if citation not in checked:
                checks.append(Evidence(citation, 'Passage shown · no exact quote supplied' if citation in by_id
                                       else 'Not in your sources', by_id.get(citation, [''])[0]))
        if not checks and by_id:
            checks.append(Evidence('', 'Not in your sources', 'No passage cited for this paragraph.'))
        yield body, checks
