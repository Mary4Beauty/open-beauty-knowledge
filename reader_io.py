"""Generate public HTML and Skill references from one validated corpus."""
from html import escape
from pathlib import PurePosixPath

from corpus import LEGACY_CHAPTERS, LOCALES


BASE = "https://mary4beauty.github.io/open-beauty-knowledge/"
LANGUAGE = {"de": "Deutsch", "en": "English", "ru": "Русский"}
LABELS = {
    "de": {
        "title": "Hautwissen für den Alltag", "summary": "Eine offene Bibliothek aus Fellbach über Hautpflege und kosmetische Behandlungen.",
        "contents": "Inhalt", "search": "Thema suchen", "clear": "Zurücksetzen", "empty": "Keine passenden Themen gefunden.",
        "sources": "Quellen", "related": "Weiterlesen", "review": "Quellen geprüft am",
        "role": "Mary4Beauty · Redaktion mit KI-Unterstützung", "edition": "Ausgabe", "offline": "Offline-Bibliothek",
        "skip": "Zum Inhalt", "language": "Sprache", "section": "Abschnitte", "source-language": "Quellsprache",
        "download": "Offline-Bibliothek herunterladen", "skill": "AI Skill herunterladen", "catalog": "Datenkatalog",
    },
    "en": {
        "title": "Skin knowledge for everyday care", "summary": "An open library from Fellbach on skincare and cosmetic treatments.",
        "contents": "Contents", "search": "Search topics", "clear": "Clear search", "empty": "No matching topics found.",
        "sources": "Sources", "related": "Read next", "review": "Sources checked on",
        "role": "Mary4Beauty · AI-assisted editorial work", "edition": "Edition", "offline": "Offline library",
        "skip": "Skip to content", "language": "Language", "section": "On this page", "source-language": "Source language",
        "download": "Download offline library", "skill": "Download AI Skill", "catalog": "Data catalogue",
    },
    "ru": {
        "title": "О коже и ежедневном уходе", "summary": "Открытая библиотека из Фелльбаха об уходе за кожей и косметических процедурах.",
        "contents": "Оглавление", "search": "Поиск по темам", "clear": "Сбросить поиск", "empty": "Подходящих тем нет.",
        "sources": "Источники", "related": "Читайте также", "review": "Источники проверены",
        "role": "Mary4Beauty · редакция с помощью ИИ", "edition": "Выпуск", "offline": "Автономная библиотека",
        "skip": "К содержанию", "language": "Язык", "section": "На этой странице", "source-language": "Язык источника",
        "download": "Скачать автономную библиотеку", "skill": "Скачать AI Skill", "catalog": "Каталог данных",
    },
}

SEARCH = """
for (const form of document.querySelectorAll('form[data-search]')) {
  const panel = form.closest('.library');
  const input = form.querySelector('input');
  const cards = panel.querySelectorAll('[data-card]');
  const groups = panel.querySelectorAll('[data-category]');
  const empty = panel.querySelector('[data-empty]');
  const normalize = value => value.normalize('NFKD').toLowerCase().replace(/ё/g, 'е')
    .replace(/ß/g, 'ss').replace(/\\p{M}/gu, '');
  const filter = () => {
    const terms = normalize(input.value).trim().split(/\\s+/);
    let matches = 0;
    for (const card of cards) {
      const corpus = normalize(card.dataset.searchText);
      card.hidden = !terms.every(term => corpus.includes(term));
      if (!card.hidden) matches++;
    }
    for (const group of groups) group.hidden = !group.querySelector('[data-card]:not([hidden])');
    empty.hidden = matches > 0;
  };
  form.addEventListener('submit', event => { event.preventDefault(); filter(); });
  form.addEventListener('reset', () => requestAnimationFrame(filter));
  input.addEventListener('input', filter);
  form.hidden = false;
}
"""

LEGACY_REDIRECT = """
const legacy = new Set(@legacy);
const target = location.hash.slice(1);
if (legacy.has(target)) location.replace('de/' + target + '/');
"""


def e(value):
    return escape(str(value), quote=True)


def page_url(locale, entry=None):
    return f"{BASE}{locale}/" + (f"{entry}/" if entry else "")


def link(url, label, attrs=""):
    return f'<a href="{e(url)}"{attrs}>{e(label)}</a>'


def nav_links(locale, path):
    return f'<nav class="languages" aria-label="{e(LABELS[locale]["language"])}">' + " ".join(
        link(path(lang), LANGUAGE[lang], f' lang="{lang}"' + (' aria-current="true"' if lang == locale else ""))
        for lang in LOCALES
    ) + "</nav>"


def chapter_href(locale, chapter_id, offline):
    if not offline:
        return f"../{chapter_id}/"
    return f"#{chapter_id}" if locale == "de" else f"#{locale}-{chapter_id}"


def source_link(source, locale):
    lang = source["language"]
    name = LANGUAGE.get(lang, lang)
    label = f'{source["label"]} · {LABELS[locale]["source-language"]} {name}'
    return link(source["url"], label, f' hreflang="{e(lang)}"')


def html_table(table):
    heading = "".join(f'<th scope="col">{e(header)}</th>' for header in table["headers"])
    rows = []
    for label, *cells in table["rows"]:
        row = "".join(f"<td>{e(cell)}</td>" for cell in cells)
        rows.append(f'<tr><th scope="row">{e(label)}</th>{row}</tr>')
    return (f'<table><caption>{e(table["caption"])}</caption>'
            f'<thead><tr>{heading}</tr></thead><tbody>{"".join(rows)}</tbody></table>')


def markdown_table(table):
    def row(cells):
        return "| " + " | ".join(cell.replace("|", r"\|") for cell in cells) + " |"

    return "\n".join([table["caption"], "", row(table["headers"]),
                      row(["---"] * len(table["headers"])), *(row(cells) for cells in table["rows"])])


def chapter(entry, entries, locale, version, offline=False):
    data = entry["locales"][locale]
    labels = LABELS[locale]
    anchor = entry["id"] if offline and locale == "de" else (
        f'{locale}-{entry["id"]}' if offline else "chapter"
    )
    title_tag = "h3" if offline else "h1"
    section_tag = "h4" if offline else "h2"
    body = [
        f'<article id="{anchor}" lang="{locale}">',
        nav_links(locale, lambda lang: chapter_href(lang, entry["id"], True) if offline else f'../../{lang}/{entry["id"]}/'),
        f'<{title_tag}>{e(data["title"])}</{title_tag}>',
        f'<p class="lead">{e(data["summary"])}</p>',
        f'<p class="metadata">{e(labels["role"])} · {e(labels["review"])} '
        f'<time datetime="{entry["reviewed"]}">{entry["reviewed"]}</time> · {e(labels["edition"])} {e(version)}</p>',
    ]
    sections = data["sections"]
    section_anchor = lambda section_id: f"{anchor}-{section_id}" if offline else section_id
    body.extend([
        f'<nav aria-label="{e(labels["section"])}"><ul>',
        *(f'<li>{link("#" + section_anchor(s["id"]), s["heading"])}</li>' for s in sections),
        "</ul></nav>",
    ])
    for section in sections:
        sid = section_anchor(section["id"])
        body.extend([f'<section id="{sid}"><{section_tag}>{e(section["heading"])}</{section_tag}>',
                     *(f'<p>{e(p)}</p>' for p in section["paragraphs"])])
        if table := section.get("table"):
            body.append(html_table(table))
        if section["citations"]:
            body.extend([f'<aside aria-label="{e(labels["sources"])}">',
                         *(source_link(data["sources"][s], locale) for s in section["citations"]),
                         "</aside>"])
        if next_id := section.get("read_next"):
            destination = entries[next_id]["locales"][locale]["title"]
            body.append(f'<p>{link(chapter_href(locale, next_id, offline), destination)}</p>')
        body.append("</section>")
    body.extend([f'<nav class="related" aria-label="{e(labels["related"])}"><strong>{e(labels["related"])}</strong><ul>',
                 *(f'<li>{link(chapter_href(locale, target, offline), entries[target]["locales"][locale]["title"])}</li>'
                   for target in entry["related"]),
                 "</ul></nav>"])
    body.append(link(f"#{locale}-contents" if offline else "../", "↑ " + labels["contents"]))
    body.append("</article>")
    return "\n".join(body)


def section_search_text(section):
    yield section["heading"]
    yield from section["paragraphs"]
    if table := section.get("table"):
        yield table["caption"]
        yield from table["headers"]
        for row in table["rows"]:
            yield from row


def landing(corpus, entries, locale, offline=False):
    labels = LABELS[locale]
    prefix = f"{locale}-" if offline else ""
    contents = f"{prefix}contents"
    library = [
        f'<section class="library" lang="{locale}" id="{contents}">',
        f'<h2>{e(labels["contents"])}</h2>',
        f'<form data-search role="search" hidden><label for="{prefix}query">{e(labels["search"])}</label>',
        f'<input id="{prefix}query" type="search" autocomplete="off">',
        f'<button type="reset">{e(labels["clear"])}</button></form>',
        f'<p role="status" data-empty hidden>{e(labels["empty"])}</p>',
    ]
    for cid, names in corpus["categories"].items():
        group = [entry for entry in entries.values() if entry["category"] == cid]
        if not group:
            continue
        library.append(f'<section data-category><h3>{e(names[locale])}</h3><div class="cards">')
        for entry in group:
            data = entry["locales"][locale]
            search = " ".join([
                data["title"], data["summary"], *data["synonyms"],
                *(text for section in data["sections"] for text in section_search_text(section)),
            ])
            url = chapter_href(locale, entry["id"], True) if offline else f'{entry["id"]}/'
            attrs = f' data-card data-search-text="{e(search)}"'
            library.append(link(url, data["title"], attrs))
        library.append("</div></section>")
    library.append("</section>")
    return "\n".join(library)


def document(locale, title, description, body, styles, canonical=None, entry_id=None, script=""):
    labels = LABELS[locale]
    seo = ""
    if canonical:
        seo = f'<link rel="canonical" href="{e(canonical)}">' + "\n".join(
            f'<link rel="alternate" hreflang="{lang}" href="{page_url(lang, entry_id)}">'
            for lang in LOCALES
        ) + f'<link rel="alternate" hreflang="x-default" href="{page_url("de", entry_id) if entry_id else BASE}">'
    return f"""<!doctype html>
<html lang="{locale}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · Mary4Beauty</title>
<meta name="description" content="{e(description)}">
{seo}
<style>{styles}</style>
</head>
<body>
<a class="skip" href="#main">{e(labels["skip"])}</a>
<main id="main" tabindex="-1">
{body}
</main>
{f'<script>{script}</script>' if script else ''}
</body>
</html>
"""


def download_links(locale):
    labels = LABELS[locale]
    return '<nav class="downloads">' + " ".join([
        link("../offline.html", labels["download"], " download"),
        link("../skill.zip", labels["skill"], " download"),
        link("../catalog.json", labels["catalog"], " download"),
    ]) + "</nav>"


def html_files(corpus, entries, styles):
    version = corpus["version"]
    files = {}
    offline = [nav_links("de", lambda lang: f"#{lang}-contents")]
    for locale, labels in LABELS.items():
        heading = f'<header><strong>Mary4Beauty · Fellbach</strong>{nav_links(locale, lambda lang: f"../{lang}/")}</header>'
        hero = f'<div class="hero"><h1>{e(labels["title"])}</h1><p>{e(labels["summary"])}</p></div>'
        index = landing(corpus, entries, locale)
        files[f"docs/{locale}/index.html"] = document(
            locale, labels["title"], labels["summary"],
            heading + hero + download_links(locale) + index, styles, page_url(locale), script=SEARCH,
        )
        offline.append(f'<div lang="{locale}"><h2>{e(labels["title"])}</h2><p>{e(labels["summary"])}</p></div>')
        offline.append(landing(corpus, entries, locale, True))
        for key, entry in entries.items():
            body = chapter(entry, entries, locale, version)
            data = entry["locales"][locale]
            files[f"docs/{locale}/{key}/index.html"] = document(
                locale, data["title"], data["summary"], body, styles, page_url(locale, key), key,
            )
            offline.append(chapter(entry, entries, locale, version, True))

    labels = LABELS["de"]
    offline.insert(0, f'<h1>Mary4Beauty · Open Beauty Knowledge</h1><p>{e(version)}</p>')
    files["docs/offline.html"] = document("de", labels["offline"], labels["summary"],
                                           "\n".join(offline), styles, script=SEARCH)
    legacy = ("[" + ",".join(f'"{key}"' for key in sorted(LEGACY_CHAPTERS)) + "]")
    root = (
        '<h1>Mary4Beauty · Open Beauty Knowledge</h1>' +
        nav_links("de", lambda lang: f"{lang}/") +
        '<ul>' +
        "".join(f'<li id="{key}">{link("de/" + key + "/", entries[key]["locales"]["de"]["title"])}</li>'
                for key in sorted(LEGACY_CHAPTERS)) +
        '</ul>'
    )
    files["docs/index.html"] = document(
        "de", "Open Beauty Knowledge", "Offene Bibliothek zur kosmetischen Hautpflege auf Deutsch, Englisch und Russisch.",
        root, styles, BASE,
        script=LEGACY_REDIRECT.replace("@legacy", legacy),
    )
    return files


def markdown(entry, entries, locale, version):
    labels = LABELS[locale]
    data = entry["locales"][locale]
    output = [
        f'# {data["title"]}', data["summary"],
        f'{entry["id"]} · {locale} · {version}',
        f'{labels["role"]} · {labels["review"]} {entry["reviewed"]}',
        f'[{labels["title"]}]({page_url(locale, entry["id"])})',
    ]
    for section in data["sections"]:
        output.extend([
            f'<a id="{section["id"]}"></a>',
            f'## {section["heading"]}', *section["paragraphs"],
            *([markdown_table(section["table"])] if "table" in section else []),
            *(f'[{data["sources"][sid]["label"]}]({data["sources"][sid]["url"]})'
              f' ({labels["source-language"]} {data["sources"][sid]["language"]})'
              for sid in section["citations"]),
        ])
        if next_id := section.get("read_next"):
            output.append(f'[{entries[next_id]["locales"][locale]["title"]}]({next_id}.md)')
    output.append(f'## {labels["related"]}')
    output.extend(f'[{entries[key]["locales"][locale]["title"]}]({PurePosixPath(key + ".md")})'
                  for key in entry["related"])
    return "\n\n".join(output) + "\n"
