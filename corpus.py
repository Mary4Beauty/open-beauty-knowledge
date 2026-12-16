"""Validate the multilingual source before it is exported."""
from collections import Counter
from datetime import date
import re
import unicodedata
from urllib.parse import urlsplit


LOCALES = ("de", "en", "ru")
SUPPORT = {"profil": 1, "redaktion": 1, "wege": 1, "faq": 15, "glossar": 20}
LEGACY_CHAPTERS = {"start", "barriere", "aqua", "micro", "vergleich", "nachher"}
ID_PATTERN = re.compile(r"[a-z][a-z0-9-]*")
VERSION_PATTERN = re.compile(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)")
PRIVATE_PATTERN = re.compile(
    r"viking://|/home/(?:pnet|nng)/|BEGIN [A-Z ]*PRIVATE KEY|github_pat_|ghp_|pnet[.]cloud",
    re.IGNORECASE,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value, label):
    require(isinstance(value, str) and value.strip(), f"{label}: expected nonempty text")
    require(not PRIVATE_PATTERN.search(value), f"{label}: private marker")


def date_value(value, label):
    text(value, label)
    parsed = date.fromisoformat(value)
    require(parsed.isoformat() == value, f"{label}: expected YYYY-MM-DD")
    return parsed


def keys(value, label, expected):
    require(isinstance(value, dict), f"{label}: expected an object")
    require(value.keys() == set(expected), f"{label}: expected only {', '.join(expected)}")


def id_list(value, label):
    require(isinstance(value, list), f"{label}: expected a list of IDs")
    require(all(isinstance(item, str) and ID_PATTERN.fullmatch(item) for item in value),
            f"{label}: invalid ID")
    require(len(value) == len(set(value)), f"{label}: duplicate ID")
    return set(value)


def normalized(value):
    return "".join(char for char in unicodedata.normalize("NFKC", value).casefold()
                   if char.isalnum())


def validate_sources(sources, label):
    require(isinstance(sources, dict), f"{label}: expected a source map")
    for source_id, source in sources.items():
        location = f"{label}/{source_id}"
        require(ID_PATTERN.fullmatch(source_id), f"{location}: invalid source ID")
        keys(source, location, ("url", "language", "label"))
        text(source["url"], location)
        url = urlsplit(source["url"])
        require(url.scheme == "https" and url.hostname and not url.username and not url.password,
                f"{location}: expected public HTTPS URL")
        require(re.fullmatch(r"[a-z]{2}(?:-[A-Z]{2})?", source["language"]),
                f"{location}: invalid source language")
        text(source["label"], location)


def number_counts(values):
    return Counter(
        number.replace(",", ".") for value in values
        for number in re.findall(r"(?<!\d)\d+(?:[.,]\d+)?", value)
    )


def validate_table(table, label):
    keys(table, label, ("caption", "headers", "rows"))
    text(table["caption"], label)
    headers, rows = table["headers"], table["rows"]
    require(isinstance(headers, list) and 2 <= len(headers) <= 4, f"{label}: expected 2–4 headers")
    require(isinstance(rows, list) and rows, f"{label}: expected table rows")
    for header in headers:
        text(header, label)
    for row in rows:
        require(isinstance(row, list) and len(row) == len(headers), f"{label}: row width differs")
        text(row[0], label)
        for cell in row[1:]:
            if cell != "":
                text(cell, label)
    empty_cells = [[cell == "" for cell in row] for row in rows]
    labels = [table["caption"], *headers, *(cell for row in rows for cell in row)]
    return len(headers), empty_cells, number_counts(labels)



def validate_figure(figure, label, sources):
    common = ("alt", "caption", "citations")
    is_image = "asset" in figure
    fields = ("asset", "width", "height") if is_image else ("layout", "nodes")
    keys(figure, label, (*common, *fields))
    for name in ("alt", "caption"):
        text(figure[name], f"{label}/{name}")
    cited = id_list(figure["citations"], f"{label}/citations")
    require(cited and cited <= sources, f"{label}: expected known figure sources")
    values = [figure["alt"], figure["caption"]]
    if is_image:
        text(figure["asset"], f"{label}/asset")
        require(re.fullmatch(r"[a-z0-9][a-z0-9-]*\.webp", figure["asset"]), f"{label}: expected a WebP filename")
        size = tuple(figure[axis] for axis in ("width", "height"))
        require(all(type(value) is int and value > 0 for value in size), f"{label}: invalid dimensions")
        return figure["asset"], size, cited, number_counts(values)
    layout, nodes = figure["layout"], figure["nodes"]
    require(layout in ("sequence", "compare", "checks"), f"{label}: unknown diagram layout")
    require(isinstance(nodes, list) and 2 <= len(nodes) <= 4, f"{label}: expected 2–4 nodes")
    for node in nodes:
        text(node, f"{label}/nodes")
    require(len(set(nodes)) == len(nodes), f"{label}: duplicated node text")
    return layout, len(nodes), cited, number_counts([*values, *nodes])


def validate_locale(content, label, sections, base, sources, minimum_sections, fingerprints):
    keys(content, label, ("title", "summary", "synonyms", "sections", "sources"))
    for name in ("title", "summary"):
        text(content[name], f"{label}/{name}")
        fingerprint = (label.split("/")[1], name, normalized(content[name]))
        require(fingerprint not in fingerprints, f"{label}: duplicate {name}")
        fingerprints.add(fingerprint)
    require(isinstance(content["synonyms"], list), f"{label}: expected synonyms list")
    for term in content["synonyms"]:
        text(term, f"{label}/synonyms")
    require(content["synonyms"], f"{label}: add search synonyms")
    require(isinstance(content["sections"], list) and len(content["sections"]) >= minimum_sections,
            f"{label}: expected at least {minimum_sections} sections")
    require(isinstance(sections, list), f"{label}: expected section IDs")
    require(len(content["sections"]) == len(sections), f"{label}: section parity")
    for expected, section, base_section in zip(sections, content["sections"], base["sections"]):
        required = {"id", "heading", "paragraphs", "citations"}
        require(isinstance(section, dict) and required <= section.keys() <= required | {"read_next", "table", "figure"},
                f"{label}/{expected}: unexpected section fields")
        require(section.get("read_next") == base_section.get("read_next"),
                f"{label}/{expected}: related article parity")
        require(section["id"] == expected, f"{label}: section order or anchor mismatch")
        text(section["heading"], f"{label}/{expected}/heading")
        require(isinstance(section["paragraphs"], list) and section["paragraphs"],
                f"{label}/{expected}: missing paragraphs")
        for paragraph in section["paragraphs"]:
            text(paragraph, f"{label}/{expected}/paragraphs")
        table_label = f"{label}/{expected}/table"
        require(("table" in section) == ("table" in base_section), f"{table_label}: table parity")
        if "table" in section:
            shape = validate_table(section["table"], table_label)
            base_shape = validate_table(base_section["table"], table_label)
            require(shape == base_shape, f"{table_label}: row count or empty cells differ")
        figure_label = f"{label}/{expected}/figure"
        require(("figure" in section) == ("figure" in base_section), f"{figure_label}: figure parity")
        if "figure" in section:
            properties = validate_figure(section["figure"], figure_label, sources)
            base_properties = validate_figure(base_section["figure"], figure_label, sources)
            require(properties == base_properties, f"{figure_label}: figure structure or source parity")
        cited = id_list(section["citations"], f"{label}/{expected}/citations")
        require(cited <= sources, f"{label}/{expected}: unknown source ID")
        require(cited == set(base_section["citations"]), f"{label}/{expected}: source parity")
        require(number_counts(section["paragraphs"]) == number_counts(base_section["paragraphs"]),
                f"{label}/{expected}: numeric parity")
    keys(content["sources"], label, sources)
    validate_sources(content["sources"], label)


def validate(data):
    """Raise if a public version would contain incomplete entries or a broken graph."""
    keys(data, "corpus", ("version", "date", "categories", "chapters", "support"))
    text(data["version"], "version")
    require(VERSION_PATTERN.fullmatch(data["version"]), "Expected a semantic version")
    release_date = date_value(data["date"], "release date")
    categories = data["categories"]
    require(isinstance(categories, dict) and categories, "Missing categories")
    for category, names in categories.items():
        require(ID_PATTERN.fullmatch(category), f"Invalid category: {category}")
        keys(names, category, LOCALES)
        for name in names.values():
            text(name, category)

    require(isinstance(data["chapters"], list), "Expected chapters list")
    require(all(isinstance(value, dict) for value in data["chapters"]), "Expected chapter objects")
    chapter_ids = id_list([value.get("id") for value in data["chapters"]], "chapters")
    require(LEGACY_CHAPTERS <= chapter_ids, "Missing legacy chapter IDs")
    require(not chapter_ids.intersection(SUPPORT), "Support ID among chapters")
    require(len(chapter_ids) in range(10, 101, 10), "Expected a complete batch of ten")
    keys(data["support"], "support", SUPPORT)
    all_ids = chapter_ids | SUPPORT.keys()
    incoming = Counter()
    fingerprints = set()

    for item in [*data["chapters"], *data["support"].values()]:
        keys(item, "entry", ("id", "category", "reviewed", "role", "sections", "related", "locales"))
        chapter_id = item["id"]
        require(chapter_id in all_ids, f"{chapter_id}: unexpected ID")
        if chapter_id in SUPPORT:
            require(data["support"][chapter_id] is item, f"{chapter_id}: support key mismatch")
        require(item["category"] in categories, f"{chapter_id}: unknown category")
        require(item["role"] == "editorial", f"{chapter_id}: unexpected editorial role")
        require(date_value(item["reviewed"], chapter_id) <= release_date, f"{chapter_id}: future review")
        id_list(item["sections"], f"{chapter_id}/sections")
        related = id_list(item["related"], f"{chapter_id}/related")
        require(chapter_id not in related and related <= all_ids, f"{chapter_id}: invalid related link")
        if chapter_id in chapter_ids:
            require(len(related & chapter_ids) >= 2, f"{chapter_id}: fewer than two linked chapters")
            incoming.update(related & chapter_ids)
        keys(item["locales"], chapter_id, LOCALES)
        base = item["locales"]["de"]
        for section in base["sections"]:
            if "read_next" in section:
                require(section["read_next"] in related,
                        f"{chapter_id}: contextual link must appear in related")
        for locale in LOCALES:
            content = item["locales"][locale]
            label = f"{chapter_id}/{locale}"
            sources = set(base["sources"])
            require(sources or chapter_id in SUPPORT, f"{label}: missing sources")
            validate_locale(content, label, item["sections"], base, sources,
                            SUPPORT.get(chapter_id, 3), fingerprints)
            for source_id in sources:
                require(content["sources"][source_id]["language"] ==
                        item["locales"]["de"]["sources"][source_id]["language"]
                        or content["sources"][source_id]["url"] !=
                        item["locales"]["de"]["sources"][source_id]["url"],
                        f"{label}/{source_id}: inconsistent source language")
    for chapter_id in chapter_ids:
        require(incoming[chapter_id] >= 2, f"{chapter_id}: fewer than two incoming chapter links")
    return data
