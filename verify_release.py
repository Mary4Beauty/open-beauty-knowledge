"""Verify the assembled corpus, public HTML, sitemap and Skill package."""
from base64 import b64decode
from html import escape, unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from corpus import LOCALES, PRIVATE_PATTERN, validate
from reader_io import BASE, figure_credit
from release_build import SKILL

ROOT = Path(__file__).resolve().parent

class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.ids = set()
        self.links = []
        self.alternates = {}
        self.canonical = None
        self.locale = None
        self.title = ""
        self.description = ""
        self.in_title = False
        self.body = path.read_text(encoding="utf-8")
        self.feed(self.body)

    def handle_starttag(self, name, attrs):
        values = dict(attrs)
        if "id" in values:
            assert values["id"] not in self.ids, (self.path, values)
            self.ids.add(values["id"])
        if name == "a" and "href" in values:
            self.links.append(values["href"])
        elif name == "html":
            self.locale = values.get("lang")
        elif name == "title":
            self.in_title = True
        elif name == "meta" and values.get("name") == "description":
            self.description = values["content"]
        elif name == "link" and values.get("rel") == "canonical":
            self.canonical = values["href"]
        elif name == "link" and values.get("rel") == "alternate":
            lang = values["hreflang"]
            assert lang not in self.alternates, (self.path, lang)
            self.alternates[lang] = values["href"]

    def handle_endtag(self, name):
        if name == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def verify_links(pages):
    for path, page in pages.items():
        for href in page.links:
            target = urlsplit(href)
            if target.scheme or target.netloc:
                assert target.scheme == "https", (path, href)
                continue
            resolved = ROOT / posixpath.normpath(
                posixpath.join(path.parent.relative_to(ROOT).as_posix(), target.path)
            ) if target.path else path
            if resolved.is_dir():
                resolved /= "index.html"
            assert resolved.is_relative_to(ROOT / "docs"), (path, href)
            assert resolved.is_file(), (path, href, resolved)
            if target.fragment:
                assert target.fragment in pages[resolved].ids, (path, href)


def verify_figure(body, figure, locale, sources, offline):
    parser = Figure()
    parser.feed(body)
    if "asset" in figure:
        asset = ROOT / "docs" / "illustrations" / figure["asset"]
        assert len(parser.images) == 1, asset
        image = parser.images[0]
        assert image["alt"] == figure["alt"], asset
        assert (int(image["width"]), int(image["height"])) == (figure["width"], figure["height"]), asset
        if offline:
            assert image["src"].startswith("data:image/webp;base64,"), asset
            assert b64decode(image["src"].split(",", 1)[1], validate=True) == asset.read_bytes(), asset
        else:
            assert image["src"] == f"../../illustrations/{asset.name}" and asset.is_file(), asset
    else:
        assert len(parser.diagrams) == 1, figure
        assert not parser.images and parser.diagrams[0]["aria-label"] == figure["alt"], figure
        assert f'diagram-{figure["layout"]}' in parser.diagrams[0]["class"].split(), figure
        assert all(f"<li>{escape(node, quote=True)}</li>" in body for node in figure["nodes"]), figure
    assert figure["caption"] in parser.caption, figure
    assert all(label in parser.caption for label in figure_credit(figure, locale)), figure
    assert parser.citations == [sources[key]["url"] for key in figure["citations"]], figure


class Figure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []
        self.diagrams = []
        self.citations = []
        self.caption = ""
        self.in_caption = False

    def handle_starttag(self, name, attrs):
        values = dict(attrs)
        if name == "img":
            self.images.append(values)
        if values.get("role") == "img" and "diagram" in values.get("class", "").split():
            self.diagrams.append(values)
        if name == "figcaption":
            self.in_caption = True
        if name == "a" and self.in_caption:
            self.citations.append(values["href"])

    def handle_endtag(self, name):
        if name == "figcaption":
            self.in_caption = False

    def handle_data(self, data):
        if self.in_caption:
            self.caption += data


def verify_site(entries):
    pages = {path: Page(path) for path in (ROOT / "docs").rglob("*.html")}
    verify_links(pages)
    expected = {ROOT / "docs/index.html", ROOT / "docs/offline.html"}
    urls = {BASE}
    root = pages[ROOT / "docs/index.html"]
    titles, descriptions = {root.title}, {root.description}
    offline = pages[ROOT / "docs/offline.html"]
    offline_body = unescape(offline.body)
    for home in [root, *(pages[ROOT / f"docs/{lang}/index.html"] for lang in LOCALES)]:
        assert '<svg class="hero-art"' in home.body, home.path
        assert 'class="topic-rail"' in home.body and 'class="topic-menu"' in home.body, home.path
        assert sum("data-card data-search-text=" in line for line in home.body.splitlines()) == len(entries), home.path
        assert {"contents", "downloads", "library-info"} <= home.ids, home.path
    for locale in LOCALES:
        for entry in ("", *entries):
            suffix = f"{entry}/" if entry else ""
            actual = ROOT / f"docs/{locale}/{suffix}index.html"
            expected.add(actual)
            page = pages[actual]
            assert page.locale == locale, actual
            assert page.canonical == f"{BASE}{locale}/{suffix}", actual
            urls.add(page.canonical)
            assert page.alternates == {
                **{lang:f"{BASE}{lang}/{suffix}" for lang in LOCALES},
                "x-default": f"{BASE}de/{suffix}" if entry else BASE,
            }, actual
            assert page.title and page.title not in titles, actual
            assert page.description and page.description not in descriptions, actual
            titles.add(page.title)
            descriptions.add(page.description)
            if entry:
                assert 'class="chapter-toc"' in page.body and 'class="breadcrumb"' in page.body, actual
                assert set(entries[entry]["sections"]) <= page.ids, actual
                value = entries[entry]["locales"][locale]
                body = unescape(page.body)
                for text in [value["summary"], *(p for section in value["sections"]
                                                  for p in section["paragraphs"])]:
                    assert f">{text}</p>" in body, (actual, text)
                    assert f">{text}</p>" in offline_body, (offline.path, locale, entry)
                for section in value["sections"]:
                    if figure := section.get("figure"):
                        section_id = section["id"]
                        offline_id = f"{entry}-{section_id}" if locale == "de" else f"{locale}-{entry}-{section_id}"
                        for markup, anchor, embedded in [(page.body, section_id, False), (offline.body, offline_id, True)]:
                            section_body = markup.split(f'<section id="{anchor}">', 1)[1].split("</section>", 1)[0]
                            verify_figure(section_body, figure, locale, value["sources"], embedded)
                    if table := section.get("table"):
                        block = body.split(f'<section id="{section["id"]}">', 1)[1].split("</section>", 1)[0]
                        offline_id = f"{entry}-{section['id']}" if locale == "de" else f"{locale}-{entry}-{section['id']}"
                        offline_block = offline_body.split(f'<section id="{offline_id}">', 1)[1].split("</section>", 1)[0]
                        for markup in (block, offline_block):
                            assert f"<caption>{table['caption']}</caption>" in markup, actual
                            assert all(f'<th scope="col">{header}</th>' in markup for header in table["headers"]), actual
                            for row_title, *cells in table["rows"]:
                                expected_row = f'<tr><th scope="row">{row_title}</th>' + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
                                assert expected_row in markup, (actual, row_title)
    assert pages.keys() == expected
    sitemap = ET.parse(ROOT / "docs/sitemap.xml")
    nodes = sitemap.findall("{*}url")
    assert len(nodes) == len(urls)
    for node in nodes:
        url = node.findtext("{*}loc")
        assert url in urls
        index = ROOT / ("docs/" + url.removeprefix(BASE) + "index.html")
        assert {link.attrib["hreflang"]:link.attrib["href"] for link in node.findall("{*}link")} == pages[index].alternates
    for locale in LOCALES:
        for key in entries:
            assert (key if locale == "de" else f"{locale}-{key}") in offline.ids
    return titles


def verify_skill(data, entries):
    ref = ROOT / SKILL / "references"
    manifest = json.loads((ref / "index.json").read_text())
    assert manifest["version"] == data["version"]
    assert manifest["entries"].keys() == entries.keys()
    assert manifest["locales"] == list(LOCALES)
    pkg = SKILL.name
    with ZipFile(ROOT / "docs/skill.zip") as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        allowed = {f"{pkg}/{name}" for name in ("SKILL.md", "README.md", "LICENSE")}
        for local in ref.rglob("*"):
            if local.is_file():
                allowed.add(f"{pkg}/references/{local.relative_to(ref).as_posix()}")
        assert set(archive.namelist()) == allowed
        for member in archive.infolist():
            assert not member.is_dir() and not (member.external_attr >> 16) & 0o111
            value = archive.read(member)
            assert not PRIVATE_PATTERN.search(value.decode("utf-8")), member.filename
            relative = member.filename.removeprefix(pkg + "/")
            path = {"README.md": ROOT / "SKILL-USAGE.md", "LICENSE": ROOT / "LICENSE"}.get(
                relative, ROOT / SKILL / relative
            )
            assert path.read_bytes() == value, member.filename
        for key, entry in entries.items():
            for locale in LOCALES:
                path = manifest["entries"][key][locale]["file"]
                assert path == f"{locale}/{key}.md"
                text = (ref / path).read_text()
                localized = entry["locales"][locale]
                assert localized["summary"] in text
                for section in localized["sections"]:
                    assert all(p in text for p in section["paragraphs"])
                    assert f'id="{section["id"]}"' in text
                    if figure := section.get("figure"):
                        assert figure["caption"] in text
                        assert all(node in text for node in figure.get("nodes", ()))
                        assert all(localized["sources"][key]["url"] in text for key in figure["citations"])
                    if table := section.get("table"):
                        assert table["caption"] in text
                        for row in (table["headers"], *table["rows"]):
                            assert "| " + " | ".join(cell.replace("|", r"\|") for cell in row) + " |" in text


def main():
    source = (ROOT / "chapters.json").read_bytes()
    data = validate(json.loads(source))
    published = json.loads((ROOT / "docs/catalog.json").read_text())
    assert published == data
    entries = {item["id"]:item for item in data["chapters"]} | data["support"]
    titles = verify_site(entries)
    verify_skill(data, entries)
    print(f"{data['version']}: {len(data['chapters'])} chapters × {len(LOCALES)} languages, "
          f"{len(data['support'])} supporting pages × {len(LOCALES)} languages, "
          f"{len(titles)} distinct indexed pages; files, links, sitemap and Skill passed")


if __name__ == "__main__":
    main()
