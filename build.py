"""Generate the standalone reader and portable Skill. Python 3.10+, no packages."""
from datetime import date
from html import escape as esc
from io import BytesIO
from pathlib import Path
import json
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'mary4beauty-open-beauty-knowledge'
SKILL = Path('skills') / NAME
REF = SKILL / 'references'
REPO = 'https://github.com/Mary4Beauty/open-beauty-knowledge'
SITE = 'https://mary4.beauty/'


def read(path):
    file = ROOT / path
    if file.resolve() != file:
        raise ValueError(f'Symlink: {path}')
    return file.read_bytes() if file.suffix == '.webp' else file.read_text(encoding='utf-8')


def build():
    data = json.loads(read('chapters.json'))
    if "categories" in data:
        from release_build import release_outputs
        return release_outputs(data, read)
    chapters = data['chapters']
    by_id = {c['id']: c for c in chapters}
    if not chapters or len(by_id) != len(chapters) or 'index' in by_id:
        raise ValueError('Missing or duplicate chapter IDs')
    if not re.fullmatch(r'\d+\.\d+\.\d+', data['version']):
        raise ValueError('Expected a semantic version')
    edition = data['version'] + ' · ' + date.fromisoformat(data['date']).isoformat()
    index = ['# Open Beauty Knowledge', edition, f'GitHub base: {REPO}/tree/main/{REF}']
    files, cards, articles = {}, [], []
    for i, c in enumerate(chapters, 1):
        key, title = c['id'], c['title']
        if not re.fullmatch('[a-z][a-z0-9-]*', key) or not c['sources'] or not c['sections']:
            raise ValueError(key)
        related = c['related']
        if not related or key in related or not set(related) <= by_id.keys():
            raise ValueError(f'Invalid links: {key}')
        label = f"{i:02} · {c['topic']}"
        index.append(f'- [{title}]({key}.md)')
        cards.append(f'<a href="#{key}"><small>{esc(label)}</small><span>{esc(title)}</span><b>↗</b></a>')
        md = ['# ' + title, edition, c['intro']]
        html = [f'<article><small>{esc(label)}</small><h2 tabindex="-1" id="{key}">{esc(title)}</h2>',
                f'<p class="lead">{esc(c["intro"])}</p>']
        for section, body in c['sections'].items():
            md.append('## ' + section)
            html.append(f'<h3>{esc(section)}</h3>')
            if isinstance(body, list):
                md.append('\n'.join('1. ' + item for item in body))
                html.append('<ol>' + ''.join('<li>' + esc(item) + '</li>' for item in body) + '</ol>')
            else:
                md.append(body)
                html.append('<p>' + esc(body) + '</p>')
        md.append('## Quellen')
        html.append('<aside><strong>Quellen · online</strong>')
        for source, path in c['sources'].items():
            if not re.fullmatch('[a-z0-9/-]+', path):
                raise ValueError(path)
            md.append(f'[{source}]({SITE}{path})')
            html.append(f'<a href="{SITE}{path}">{esc(source)} ↗</a>')
        html.append('</aside><nav aria-label="Weiterlesen">')
        md.append('## Weiterlesen')
        for target in related:
            other = by_id[target]['title']
            md.append(f'[{other}]({target}.md)')
            html.append(f'<a href="#{target}">{esc(other)} →</a>')
        html.append('</nav><a href="#kapitel">↑ Übersicht</a></article>')
        articles.append('\n'.join(html))
        files[REF / (key + '.md')] = '\n\n'.join(md) + '\n'
    files[REF / 'index.md'] = '\n\n'.join(index) + '\n'
    page = read('reader.html').replace('@edition', edition).replace('@count', str(len(cards)))
    files[Path('docs/index.html')] = page.replace('@cards', '\n'.join(cards)).replace('@articles', '\n'.join(articles))
    bundle = BytesIO()
    with zipfile.ZipFile(bundle, 'w') as archive:
        for path, content in {**files, SKILL / 'SKILL.md': read(SKILL / 'SKILL.md'),
                              SKILL / 'LICENSE': read('LICENSE')}.items():
            if re.search(r'viking://|/home/|BEGIN .*PRIVATE KEY|github_pat_|ghp_|pnet[.]cloud', content, re.I):
                raise ValueError(f'Private marker in {path}')
            if path.is_relative_to(SKILL):
                archive.writestr(zipfile.ZipInfo(str(path.relative_to('skills'))), content.encode())
    files[Path('docs/skill.zip')] = bundle.getvalue()
    return files


if __name__ == '__main__':
    outputs = build()
    stale = set((ROOT / REF).glob('*.md')) - {ROOT / p for p in outputs}
    if stale:
        sys.exit(f'Review obsolete references before release: {stale}')
    for path, content in outputs.items():
        out = ROOT / path
        if out.resolve() != out:
            sys.exit(f'Unsafe output: {path}')
        blob = content.encode() if isinstance(content, str) else content
        if '--check' in sys.argv:
            if not out.is_file() or out.read_bytes() != blob:
                sys.exit(f'Rebuild required: {path}')
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(blob)
    print(f'{len(outputs)} release files verified or written')
