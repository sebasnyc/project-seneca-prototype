"""Turn OpenStax book source (github.com/openstax/osbooks-*) into a textbook pack folder.

  git clone --depth 1 --filter=blob:none --sparse https://github.com/openstax/osbooks-chemistry-bundle chem
  (cd chem && git sparse-checkout set collections modules)
  python tools/openstax_pack.py chem/collections/chemistry-2e.collection.xml --id openstax-chemistry \
      --title "Chemistry (OpenStax)" --subject Chemistry --out packs-src/chemistry
  python tools/build_pack.py build packs-src/chemistry openstax-chemistry.senecapack

Several --collection paths may be given for multi-volume books. Figures become their captions,
MathML becomes linear text, worked examples and key equations are kept, end-of-chapter exercises are dropped.
"""
import argparse
import json
from pathlib import Path
import re

from defusedxml.ElementTree import parse

SKIP_SECTIONS = {'exercises', 'review-questions', 'review-conceptual-questions', 'problems', 'additional-problems',
                 'challenge-problems', 'conceptual-questions', 'section-exercises', 'review-exercises',
                 'practice-test', 'chapter-review', 'free-response', 'homework', 'bring-together-exercises',
                 'references', 'chapter-objectives', 'learning-objectives'}
LICENSES = {'by/4.0': 'CC BY 4.0', 'by-sa/4.0': 'CC BY-SA 4.0', 'by-nc/4.0': 'CC BY-NC 4.0', 'by-nc-sa/4.0': 'CC BY-NC-SA 4.0'}
SUBSCRIPT = str.maketrans('0123456789+-()', '₀₁₂₃₄₅₆₇₈₉₊₋₍₎')


def tag(node):
    return node.tag.rsplit('}', 1)[-1]


def child(node, name):
    return next((c for c in node if tag(c) == name), None)


def math(node):
    name, kids = tag(node), list(node)
    parts = [math(k) for k in kids]
    if name in {'mi', 'mn', 'mo', 'mtext', 'ms'}:
        text = (node.text or '').strip()
        return f' {text} ' if name == 'mo' and text in {'=', '+', '−', '-', '<', '>', '≤', '≥', '→', '⇌', '×', '≈'} else text
    if name == 'mfrac' and len(parts) == 2:
        a, b = (p.strip() if re.fullmatch(r'[^\s+\-−=×/]+', p.strip()) else f'({p.strip()})' for p in parts)
        return f'({a}/{b})'
    if name == 'msup' and len(parts) == 2:
        return f'{parts[0]}^{parts[1]}' if len(parts[1]) == 1 else f'{parts[0]}^({parts[1]})'
    if name == 'msub' and len(parts) == 2:
        return parts[0] + (parts[1].translate(SUBSCRIPT) if re.fullmatch(r'[0-9+\-()]+', parts[1]) else '_' + parts[1])
    if name == 'msubsup' and len(parts) == 3:
        return f'{parts[0]}_{parts[1]}^({parts[2]})'
    if name == 'msqrt':
        return f'√({"".join(parts)})'
    if name == 'mroot' and len(parts) == 2:
        return f'root{parts[1]}({parts[0]})'
    if name in {'munderover'} and len(parts) == 3:
        return f'{parts[0]}[{parts[1]} to {parts[2]}] '
    if name in {'munder', 'mover'} and len(parts) == 2:
        return parts[0] + (parts[1] if parts[1] in {'→', '¯', '^', '˙', '⇀'} else f'[{parts[1]}]')
    if name == 'mfenced':
        return f'({", ".join(parts)})'
    if name == 'mtable':
        return '; '.join(p for p in parts if p.strip())
    if name in {'mtr', 'mlabeledtr'}:
        return '  '.join(parts)
    if name in {'annotation', 'annotation-xml'}:
        return ''
    return ''.join(parts)


def inline(node):
    """Flatten inline markup to readable text."""
    out = [node.text or '']
    for kid in node:
        name = tag(kid)
        if name == 'math':
            out.append(' ' + re.sub(r'\s+', ' ', math(kid)).strip() + ' ')
        elif name == 'sub':
            text = inline(kid)
            if re.fullmatch(r'[0-9+\-()]+', text):
                out.append(text.translate(SUBSCRIPT))
            elif re.fullmatch(r'[A-Za-z]{1,3}', text) and re.search(r'[A-Z]$', ''.join(out)):
                out.append(text)  # S_N2 -> SN2, K_a -> Ka: searchable as written by students
            else:
                out.append('_' + text)
        elif name == 'sup':
            out.append('^' + inline(kid))
        elif name in {'media', 'image', 'footnote'}:
            pass
        elif name == 'newline':
            out.append('\n')
        else:
            out.append(inline(kid))
        out.append(kid.tail or '')
    return ''.join(out)


def clean(text):
    text = re.sub(r'[ \t ]+', ' ', text)
    text = re.sub(r'\(\s*\)|\(\s*see\s*\)', '', text)
    text = re.sub(r' +([,.;:)])', r'\1', text)
    return re.sub(r'\n\s*', '\n', text).strip()


def blocks(node, heading, out, depth=3):
    """Append markdown blocks for a module body."""
    for kid in node:
        name = tag(kid)
        cls = set((kid.get('class') or '').split())
        if name in {'title', 'metadata', 'media'}:
            continue
        if name == 'section':
            if cls & SKIP_SECTIONS:
                continue
            title = child(kid, 'title')
            sub = clean(inline(title)) if title is not None else ''
            out.append(f'{"#" * min(depth, 6)} {heading} › {sub}' if sub else '')
            blocks(kid, heading, out, depth + 1)
        elif name == 'para':
            text = clean(inline(kid))
            if text:
                out.append(text)
        elif name == 'list':
            items = [clean(inline(item)) for item in kid if tag(item) == 'item']
            if any(items):
                out.append('\n'.join(f'- {item}' for item in items if item))
        elif name == 'equation':
            text = clean(inline(kid))
            if text:
                out.append(f'    {text}')
        elif name == 'figure':
            caption = child(kid, 'caption')
            if caption is not None and clean(inline(caption)):
                out.append('Figure: ' + clean(inline(caption)))
        elif name == 'table':
            rows = [' | '.join(clean(inline(entry)) for entry in row if tag(entry) == 'entry')
                    for row in kid.iter() if tag(row) == 'row']
            if rows:
                out.append('\n'.join(r for r in rows if r.strip(' |')))
        elif name == 'exercise':
            if tag(node) in {'example', 'note'}:
                blocks(kid, heading, out, depth)
        elif name in {'example', 'note'}:
            title = child(kid, 'title')
            label = 'Example' if name == 'example' else 'Note'
            if title is not None and clean(inline(title)):
                out.append(f'{label}: {clean(inline(title))}')
            blocks(kid, heading, out, depth)
        elif name in {'problem', 'solution', 'commentary', 'content', 'div', 'span', 'quote', 'preformat', 'code'}:
            if name in {'quote', 'preformat', 'code'} and not list(kid):
                text = clean(inline(kid))
                if text:
                    out.append(text)
            else:
                if name == 'solution':
                    out.append('Solution:')
                blocks(kid, heading, out, depth)
        elif name == 'glossary':
            for definition in kid:
                term, meaning = child(definition, 'term'), child(definition, 'meaning')
                if term is not None and meaning is not None:
                    out.append(f'{clean(inline(term))}: {clean(inline(meaning))}')


def chapters(content):
    """Yield (title, [module ids]) for each subcollection that directly holds modules."""
    for node in content:
        if tag(node) != 'subcollection':
            continue
        title = clean(inline(child(node, 'title')))
        inner = child(node, 'content')
        modules = [m.get('document') for m in inner if tag(m) == 'module']
        if modules:
            yield title, modules
        if any(tag(m) == 'subcollection' for m in inner):
            yield from chapters(inner)


def convert(collection):
    root = parse(collection).getroot()
    meta = child(root, 'metadata')
    title = clean(inline(child(meta, 'title')))
    slug = clean(inline(child(meta, 'slug')))
    url = child(meta, 'license').get('url', '')
    licence = next((name for key, name in LICENSES.items() if url.rstrip('/').endswith(key)), None)
    if licence is None:
        raise ValueError(f'{title}: unsupported license {url}')
    modules = Path(collection).resolve().parents[1] / 'modules'
    lines = [f'# {title}', f'{title} by OpenStax, {licence}. Access for free at https://openstax.org/details/books/{slug}']
    for number, (chapter, ids) in enumerate(chapters(child(root, 'content')), 1):
        lines.append(f'# {number} {chapter}')
        section = 0
        for ident in ids:
            document = parse(modules / ident / 'index.cnxml').getroot()
            name = clean(inline(child(document, 'title')))
            intro = name.casefold() == 'introduction'
            if not intro:
                section += 1
            heading = f'{number} {chapter} › Introduction' if intro else f'{number}.{section} {name}'
            lines.append(f'## {heading}')
            body = []
            blocks(child(document, 'content'), heading, body)
            lines.extend(b for b in body if b)
    return {'title': title, 'slug': slug, 'license': licence}, '\n\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('collections', nargs='+', type=Path)
    parser.add_argument('--id', required=True)
    parser.add_argument('--title', required=True)
    parser.add_argument('--subject', required=True)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=False)
    sources = []
    for collection in args.collections:
        info, text = convert(collection)
        name = info['slug'] + '.md'
        (args.out / name).write_text(text, 'utf-8')
        url = f'https://openstax.org/details/books/{info["slug"]}'
        sources.append({'file': name, 'title': info['title'], 'author': 'OpenStax', 'license': info['license'], 'url': url,
                        'attribution': f'{info["title"]} by OpenStax is licensed under {info["license"]}. Access for free at {url}'})
        print(f'{info["title"]}: {len(text):,} characters')
    (args.out / 'pack.json').write_text(json.dumps({'id': args.id, 'title': args.title, 'subject': args.subject,
                                                    'sources': sources}, indent=2) + '\n', 'utf-8')


if __name__ == '__main__':
    main()
