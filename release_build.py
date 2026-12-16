"""Deterministic exports for the multilingual library."""
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path
from xml.etree import ElementTree as ET
import zipfile

from corpus import LOCALES, PRIVATE_PATTERN, validate
from reader_io import BASE, LABELS, html_files, markdown, page_url


NAME = "mary4beauty-open-beauty-knowledge"
SKILL = Path("skills") / NAME
REF = SKILL / "references"


def sitemap(entries):
    xmlns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    xhtml = "http://www.w3.org/1999/xhtml"
    ET.register_namespace("", xmlns)
    ET.register_namespace("xhtml", xhtml)
    root = ET.Element(f"{{{xmlns}}}urlset")
    for chapter_id in (None, *entries):
        targets = {lang: page_url(lang, chapter_id) for lang in LOCALES}
        targets["x-default"] = targets["de"] if chapter_id else BASE
        for url in dict.fromkeys(targets.values()):
            node = ET.SubElement(root, f"{{{xmlns}}}url")
            ET.SubElement(node, f"{{{xmlns}}}loc").text = url
            for lang, target in targets.items():
                ET.SubElement(node, f"{{{xhtml}}}link", {"rel": "alternate", "hreflang": lang, "href": target})
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def portable_archive(files):
    out = BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, body in sorted(files.items()):
            # A fixed timestamp and file mode keep matching source builds reproducible.
            info = zipfile.ZipInfo(path.relative_to("skills").as_posix())
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, body)
    return out.getvalue()


def reference_files(corpus, entries):
    files = {}
    manifest = {"version": corpus["version"], "locales": list(LOCALES), "entries": {}}
    for locale in LOCALES:
        index = [f'# {LABELS[locale]["title"]}', corpus["version"]]
        for key, entry in entries.items():
            local = entry["locales"][locale]
            files[REF / locale / f"{key}.md"] = markdown(entry, entries, locale, corpus["version"])
            record = manifest["entries"].setdefault(key, {})
            record[locale] = {
                "file": f"{locale}/{key}.md",
                "title": local["title"],
                "synonyms": local["synonyms"],
                "url": page_url(locale, key),
                "sections": [s["id"] for s in local["sections"]],
            }
            index.append(f'- [{local["title"]}]({key}.md)')
        files[REF / locale / "index.md"] = "\n\n".join(index) + "\n"

    for key in ("index", *entries):
        pairs = [f'- [{LABELS[lang]["contents"] if key == "index" else entries[key]["locales"][lang]["title"]}]({lang}/{key}.md)'
                 for lang in LOCALES]
        files[REF / f"{key}.md"] = f"# Mary4Beauty · {corpus['version']}\n\n" + "\n".join(pairs) + "\n"
    files[REF / "index.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return files


def release_outputs(data, read):
    corpus = validate(data)
    entries = {item["id"]: item for item in corpus["chapters"]} | corpus["support"]
    styles = read("reader.css")
    figures = {
        section["figure"]["asset"]
        for entry in entries.values()
        for section in entry["locales"]["de"]["sections"]
        if "asset" in section.get("figure", {})
    }
    assets = {asset: read(Path("illustrations") / asset) for asset in sorted(figures)}
    for asset, blob in assets.items():
        if not isinstance(blob, bytes) or blob[:4] != b"RIFF" or blob[8:12] != b"WEBP":
            raise ValueError(f"Invalid WebP: {asset}")
    embedded = {asset: f"data:image/webp;base64,{b64encode(blob).decode('ascii')}" for asset, blob in assets.items()}
    files = {
        Path(path): body
        for path, body in html_files(corpus, entries, styles, read("reader-bloom.svg").strip(), embedded).items()
    }
    references = reference_files(corpus, entries)
    files.update(references)
    files[Path("docs/catalog.json")] = json.dumps(corpus, ensure_ascii=False, indent=2) + "\n"
    files[Path("docs/sitemap.xml")] = sitemap(entries)
    package = {**references, SKILL / "SKILL.md": read(SKILL / "SKILL.md"),
               SKILL / "LICENSE": read("LICENSE"), SKILL / "README.md": read("SKILL-USAGE.md")}
    for path, body in (files | package).items():
        value = body.decode("utf-8") if isinstance(body, bytes) else body
        if PRIVATE_PATTERN.search(value):
            raise ValueError(f"Private marker in {path}")
    files.update({Path("docs/illustrations") / asset: blob for asset, blob in assets.items()})
    files[Path("docs/skill.zip")] = portable_archive(package)
    return files
