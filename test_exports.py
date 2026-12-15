"""Exercise the renderer with a synthetic corpus before editorial integration."""
from collections import Counter
import copy
from html.parser import HTMLParser
from io import BytesIO
from pathlib import PurePosixPath
import posixpath
from urllib.parse import urlsplit
from zipfile import ZipFile

from corpus import LEGACY_CHAPTERS, LOCALES, SUPPORT
from release_build import release_outputs


class Links(HTMLParser):
    def __init__(self, value):
        super().__init__()
        self.ids = Counter()
        self.links = []
        self.feed(value)

    def handle_starttag(self, name, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids[attrs["id"]] += 1
        if name == "a" and "href" in attrs:
            self.links.append(attrs["href"])


ids = sorted(LEGACY_CHAPTERS) + ["vorher", "beratung", "termin", "reaktion"]


def entry(key, count, related):
    ids = [f"part-{i}" for i in range(count)]
    return dict(
        id=key, category="topic", role="editorial", reviewed="2026-12-15",
        related=related, sections=ids, locales={
            lang: dict(
                title=f"{key} title", summary=f"{key} summary", synonyms=["synonym"],
                sections=[dict(id=sid, heading=f"Heading {sid}", paragraphs=["Some text 12."],
                               citations=["public"]) for sid in ids],
                sources={"public": {"url": "https://example.com/", "language": "en", "label": "Source"}},
            ) for lang in LOCALES
        },
    )


data = dict(
    version="0.2.0", date="2026-12-15", categories={"topic": dict.fromkeys(LOCALES, "Category")},
    chapters=[entry(key, 3, [ids[(i + 1) % len(ids)], ids[(i + 2) % len(ids)]]) for i, key in enumerate(ids)],
    support={key: entry(key, count, ids[:2]) for key, count in SUPPORT.items()},
)
# The test never writes fabricated article data to the repository.
outputs = release_outputs(data, lambda file: "")
pages = {key.as_posix(): Links(value) for key, value in outputs.items() if key.suffix == ".html"}
assert len(pages) == 2 + len(LOCALES) * (1 + len(ids) + len(SUPPORT))
for page, content in pages.items():
    assert all(n == 1 for n in content.ids.values()), (page, content.ids)
    for href in content.links:
        url = urlsplit(href)
        if url.scheme:
            continue
        target = posixpath.normpath(posixpath.join(posixpath.dirname(page), url.path)) if url.path else page
        if url.path.endswith("/"):
            target += "/index.html"
        assert PurePosixPath(target) in outputs, (page, href, target)
        if url.fragment:
            assert url.fragment in pages[target].ids, (page, href, target)
with ZipFile(BytesIO(outputs[PurePosixPath("docs/skill.zip")])) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist()))
    for lang in LOCALES:
        for key in list(ids) + list(SUPPORT):
            assert f"mary4beauty-open-beauty-knowledge/references/{lang}/{key}.md" in z.namelist()
bad = copy.deepcopy(data)
del bad["chapters"][0]["locales"]["en"]
try:
    release_outputs(bad, lambda file: "")
except ValueError as error:
    assert "expected only" in str(error)
else:
    raise AssertionError("Incomplete locale accepted")
bad = copy.deepcopy(data)
bad["chapters"][0]["locales"]["ru"]["sections"][0]["paragraphs"] = ["Some text 13."]
try:
    release_outputs(bad, lambda file: "")
except ValueError as error:
    assert "numeric parity" in str(error)
else:
    raise AssertionError("Numeric mismatch accepted")
print(f"{len(pages)} HTML files checked for links and fragments, ZIP and negative cases passed")
