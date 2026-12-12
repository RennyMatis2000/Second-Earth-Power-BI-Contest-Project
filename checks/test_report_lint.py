import codecs
import copy
import json
import re
from pathlib import Path

import pytest
from recount import registry_entries
from write_results import DAX_RESULTS, MODEL_DEFINITION

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "checks"
REPORT = ROOT / "report" / "SecondEarth.Report"
PAGES = REPORT / "definition" / "pages"
MODEL_TABLES = MODEL_DEFINITION / "tables"
STATIC = REPORT / "StaticResources"
RESOURCES = STATIC / "RegisteredResources"
PAGE_WIDTH, PAGE_HEIGHT = 1920, 1080
MIN_FONT_SIZE = 12
MAX_VISIBLE_PAGES = 3
MIN_BUILT_IN_SHARE = 0.75
STARTER_PAGES = {"Read Me", "Judging Criteria", "Data Overview", "Data Dictionary"}
REPORT_PAGES = ["The Census", "The Shortlist", "The method"]
TOOLTIP_PAGES = ["Planet card"]
TOOLTIP_BINDING = "Tooltip"
DRILL_LANDING = "The Shortlist"
DRILL_BINDING = "Drillthrough"
HIDDEN = "HiddenInViewMode"
NAVIGATOR = "pageNavigator"
NAVIGATOR_BOX = (1390, 16, 430, 44)
NAVIGATOR_HIDES = ("showHiddenPages", "showTooltipPages")
NAVIGATOR_SHAPE = "'pill'"
OLD_NAMES = re.compile(r"\bhow we decided\b|\bour tiers\b", re.IGNORECASE)
REPORT_TEXT = {".json", ".tmdl", ".pbir", ".pbism", ".pbip", ".platform"}
CUSTOM_VISUAL_TYPE = re.compile(r"^[A-Za-z]+[0-9A-Fa-f]{32}$")
PLANTED_VISUAL = "plantedChart7E15AEF80B9E4D4F8E12924291ECE89A"
BUILT_IN_VISUALS = {
    "actionButton",
    "advancedSlicerVisual",
    "areaChart",
    "barChart",
    "card",
    "cardVisual",
    "clusteredBarChart",
    "clusteredColumnChart",
    "columnChart",
    "funnel",
    "image",
    "kpi",
    "lineChart",
    "pageNavigator",
    "pivotTable",
    "scatterChart",
    "shape",
    "slicer",
    "tableEx",
    "textbox",
}
SVG_SOURCE = re.compile(r"data:image/svg|\.svg\b", re.IGNORECASE)
IMAGE_URL = "ImageUrl"
TABLE_TYPES = {"tableEx", "pivotTable"}
HEX = re.compile(r"(?:#|%23)([0-9A-Fa-f]{8}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{3,4})\b")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
ZERO = re.compile(r"0+(?:\.0*)?[DLM]?")
DIGIT = re.compile(r"\d")
ALT_TEXT_ROW = ("measure", "alt_text")
MAX_ALT_TEXT = 250
TOOLTIPS = {
    "e2a0c3n5u5s0000p0001/c3n5u5s00000000v0009": "Planet card",
    "e2a0s4o7r3t0000p0002/22a00000000000000007": "Planet card",
    "e2a0s4o7r3t0000p0002/22a00000000000000010": "Planet card",
    "e2a0t3h7t5s0000p0003/3e57c1c1e5000000a014": "Planet card",
}
NO_TOOLTIP_TYPES = {"textbox", "actionButton", "pageNavigator", "shape"}
CARD_TYPES = {"cardVisual", "card"}
PX_PER_PT = 4 / 3
SEGOE_EM = 2048
SEGOE_LINE = (2210 + 514) / SEGOE_EM
SEGOE_BASELINE = 2210 / SEGOE_EM
SEGOE_ASCENT = 1516 / SEGOE_EM
SEGOE_DESCENT = 481 / SEGOE_EM
CARD_LABEL_PT = 12
DAX_BINDING = re.compile(r'"([^"]+)"\s*,\s*(?:_Measures|\'_Measures\')?\[([^\]]+)\]')
NAMES_EXPORT = "file-all"
PLANTED_ALT = "Alt Three Tests Header"
STAR_LINE = re.compile(r"^Orbits (.+?), a class ")
MEASURE_KEYS = {"Measure", "Aggregation"}
TMDL_TABLE = re.compile(r"^table\s+('(?:[^']|'')*'|[^\s=]+)")
TMDL_MEASURE = re.compile(r"^\tmeasure\s+('(?:[^']|'')*'|[^\s=]+)")
TMDL_FOLDER = re.compile(r"^\t\tdisplayFolder:\s*(.*?)\s*$")
TMDL_FIELD = re.compile(r"^\t(?:measure|column)\s+('(?:[^']|'')*'|[^\s=]+)")
TMDL_CATEGORY = re.compile(r"^\t\tdataCategory:\s*(.*?)\s*$")
LINE_OBJECT_SUFFIX = "referenceline"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def starts_with_bom(path: Path) -> bool:
    with path.open("rb") as file:
        return file.read(len(codecs.BOM_UTF8)) == codecs.BOM_UTF8


def pages(report: Path = REPORT) -> list[tuple[Path, dict]]:
    return [
        (folder, load(folder / "page.json"))
        for folder in sorted((report / "definition" / "pages").iterdir())
        if folder.is_dir()
    ]


def visible_pages(report: Path = REPORT) -> list[tuple[Path, dict]]:
    return [
        (folder, page)
        for folder, page in pages(report)
        if page.get("visibility") != HIDDEN
    ]


def reachable_pages(report: Path = REPORT) -> list[str]:
    folder = report / "definition" / "pages"
    found = []
    for name in load(folder / "pages.json")["pageOrder"]:
        page = load(folder / name / "page.json")
        binding = page.get("pageBinding")
        if page.get("visibility") != HIDDEN or (
            binding and binding.get("type") != TOOLTIP_BINDING
        ):
            found.append(page["displayName"])
    return found


def is_tooltip_page(page: dict) -> bool:
    return (
        page.get("type") == TOOLTIP_BINDING
        or page.get("pageBinding", {}).get("type") == TOOLTIP_BINDING
    )


def page_set_problems(order: list[str], found: dict[str, dict]) -> list[str]:
    expected = REPORT_PAGES + TOOLTIP_PAGES
    problems = []
    if sorted(order) != sorted(found):
        problems.append(
            f"pages.json lists {sorted(order)}, the page folders are {sorted(found)}"
        )
    if len(order) != len(expected):
        problems.append(
            f"pages.json lists {len(order)} pages, needs exactly {len(expected)}"
        )
    listed = [found[name] for name in order if name in found]
    names = [page["displayName"] for page in listed]
    if names != expected:
        problems.append(f"pages.json lists {names} in order, needs {expected}")
    for page in listed:
        name, hidden = page["displayName"], page.get("visibility") == HIDDEN
        tooltip = is_tooltip_page(page)
        if name in STARTER_PAGES:
            problems.append(f"{name} is a starter page; delete it")
        if tooltip and not hidden:
            problems.append(f"{name} is a tooltip page a reader can see; hide it")
        if name in TOOLTIP_PAGES and not (
            page.get("type") == TOOLTIP_BINDING
            and page.get("pageBinding", {}).get("type") == TOOLTIP_BINDING
        ):
            problems.append(f"{name} needs page type and binding Tooltip")
        if name in REPORT_PAGES and (hidden or tooltip):
            problems.append(f"{name} must be a visible page")
        if name in REPORT_PAGES and "pageBinding" in page:
            kind = page["pageBinding"].get("type")
            if name != DRILL_LANDING:
                problems.append(f"{name} must have no page binding; it has {kind}")
            elif kind != DRILL_BINDING:
                problems.append(
                    f"{name} may have only a {DRILL_BINDING} page binding; it has {kind}"
                )
    return problems


def page_set(report: Path = REPORT) -> tuple[list[str], dict[str, dict]]:
    order = load(report / "definition" / "pages" / "pages.json")["pageOrder"]
    return order, {folder.name: page for folder, page in pages(report)}


def projected_columns(visual: dict) -> list[tuple[str, str]]:
    return [
        (column["Expression"]["SourceRef"]["Entity"], column["Property"])
        for role in visual["visual"].get("query", {}).get("queryState", {}).values()
        for projection in role.get("projections", [])
        if (column := projection["field"].get("Column"))
    ]


def shows_pages_it_should_not(navigator: dict) -> list[str]:
    return [
        name
        for card in navigator["visual"].get("objects", {}).get("pages", [])
        for name in NAVIGATOR_HIDES
        if literal(card.get("properties", {}).get(name)) == "true"
    ]


def navigator_shape(navigator: dict) -> str | None:
    return next(
        (
            literal(card.get("properties", {}).get("tileShape"))
            for card in navigator["visual"].get("objects", {}).get("shape", [])
        ),
        None,
    )


def band_problems(found: dict[str, list[dict]]) -> list[str]:
    problems = []
    for page, placed in found.items():
        navigators = [v for v in placed if v["visual"]["visualType"] == NAVIGATOR]
        if [box(v) for v in navigators] != [NAVIGATOR_BOX]:
            problems.append(
                f"{page}: needs one page navigator at {NAVIGATOR_BOX}, "
                f"has {[box(v) for v in navigators]}"
            )
        for navigator in navigators:
            if shown := shows_pages_it_should_not(navigator):
                problems.append(f"{page}: the navigator sets {shown} on")
            if (shape := navigator_shape(navigator)) != NAVIGATOR_SHAPE:
                problems.append(
                    f"{page}: the navigator's tileShape is {shape}, not {NAVIGATOR_SHAPE}"
                )
    return problems


def band(report: Path = REPORT) -> dict[str, list[dict]]:
    return {
        page["displayName"]: page_visuals(folder)
        for folder, page in visible_pages(report)
    }


def stray_hexes(texts: dict[str, str], roles: set[str]) -> list[str]:
    """Each hex colour in the texts that no role holds, written plainly or URL-encoded (%23) as
    an SVG data URI in a measure writes it."""
    return sorted(
        f"{where}: #{match} ({theme_colour(match)})"
        for where, text in texts.items()
        for match in HEX.findall(text)
        if theme_colour(match) not in roles
    )


def role_colours() -> set[str]:
    theme = load(ROOT / "theme" / "roles.json")
    return {colour.upper() for colour in theme["roles"].values()}


def visuals(folder: Path) -> list[dict]:
    found = []
    for path in sorted(folder.glob("visuals/*/visual.json")):
        container = load(path)
        if "visual" in container and not container.get("isHidden"):
            found.append(container)
    return found


def page_visuals(folder: Path) -> list[dict]:
    found = []
    for path in sorted(folder.glob("visuals/*/visual.json")):
        container = load(path)
        if "visual" in container:
            found.append(container)
    return found


def visible_visuals(report: Path = REPORT) -> list[tuple[str, dict]]:
    return [
        (page["name"], visual)
        for folder, page in visible_pages(report)
        for visual in visuals(folder)
    ]


def registry_files(kind: str) -> list[Path]:
    """A per-page registry: one JSON file per page (and per shared set) under checks/<kind>/."""
    return sorted((CHECKS / kind).glob("*.json"))


def decorative() -> set[tuple[str, str]]:
    return {
        (entry["page"], entry["visual"])
        for path in registry_files("decorative")
        for entry in load(path)["visuals"]
    }


def static_text_allowed() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path in registry_files("static_text"):
        held = load(path)
        found.setdefault(held["page"], set()).update(held["numbers"])
    return found


def is_custom(visual: dict, report: Path = REPORT) -> bool:
    custom = set(
        load(report / "definition" / "report.json").get("publicCustomVisuals", [])
    )
    visual_type = visual["visual"]["visualType"]
    return visual_type in custom or bool(CUSTOM_VISUAL_TYPE.match(visual_type))


def has_alt_text(visual: dict) -> bool:
    for general in (
        visual["visual"].get("visualContainerObjects", {}).get("general", [])
    ):
        expr = general.get("properties", {}).get("altText", {}).get("expr", {})
        if "Measure" in expr or "Aggregation" in expr:
            return True
        if expr.get("Literal", {}).get("Value", "''").strip("'").strip():
            return True
    return False


def alt_measure(visual: dict) -> str | None:
    for general in (
        visual["visual"].get("visualContainerObjects", {}).get("general", [])
    ):
        expr = general.get("properties", {}).get("altText", {}).get("expr", {})
        if "Measure" in expr:
            return expr["Measure"]["Property"]
    return None


def exported_names(exported: dict) -> list[str]:
    rows = exported[NAMES_EXPORT]
    stars = [STAR_LINE.match(row["star_line"]) for row in rows]
    assert rows and all(stars), (
        f"every {NAMES_EXPORT} row needs a star_line that names its star: "
        f"{[row['star_line'] for row, star in zip(rows, stars) if not star]}"
    )
    names = {row["title"] for row in rows} | {star.group(1) for star in stars}
    return sorted(names, key=len, reverse=True)


def without_names(text: str, names: list[str]) -> str:
    for name in names:
        text = text.replace(name, "")
    return text


def bound_texts(entries: list[dict], exported: dict) -> dict[str, list[str]]:
    found: dict[str, dict[str, None]] = {}
    for entry in entries:
        query = (CHECKS / "dax" / entry["dax"]).read_text(encoding="utf-8-sig")
        for column, measure in DAX_BINDING.findall(query):
            for row in exported.get(entry["id"], []):
                if column in row and row.get(ALT_TEXT_ROW[0], measure) == measure:
                    found.setdefault(measure, {})[row[column]] = None
    return {measure: list(texts) for measure, texts in found.items()}


def tab_order(visual: dict):
    return visual.get("position", {}).get("tabOrder")


def box(visual: dict) -> tuple:
    return tuple(visual["position"][key] for key in ("x", "y", "width", "height"))


def bands(visuals: list[dict], start: str, size: str) -> list[list[dict]]:
    found: list[list[dict]] = []
    end = None
    for visual in sorted(visuals, key=lambda v: v["position"][start]):
        position = visual["position"]
        if end is None or position[start] >= end:
            found.append([])
            end = position[start]
        found[-1].append(visual)
        end = max(end, position[start] + position[size])
    return found


def reading_order(visuals: list[dict]) -> list[dict]:
    """Order boxes by recursive XY-cut: split at a horizontal line no box crosses, top part first, else at a vertical one, left part first, and recurse; boxes no line separates read by y, then x, and layers in one box from the bottom up (z)."""
    for start, size in (("y", "height"), ("x", "width")):
        parts = bands(visuals, start, size)
        if len(parts) > 1:
            return [visual for part in parts for visual in reading_order(part)]
    return sorted(
        visuals,
        key=lambda v: (
            v["position"]["y"],
            v["position"]["x"],
            v["position"].get("z", 0),
        ),
    )


def sequence(visuals: list[dict]) -> str:
    return ", ".join(
        f"{v['name']} ({alt_measure(v) or v['visual']['visualType']})" for v in visuals
    )


def tab_order_problem(page: str, visuals: list[dict]) -> str | None:
    expected = reading_order(visuals)
    actual = sorted(visuals, key=lambda v: (tab_order(v) is None, -(tab_order(v) or 0)))
    if [v["name"] for v in expected] == [v["name"] for v in actual]:
        return None
    return (
        f"{page}:\n  reading order:                {sequence(expected)}\n"
        f"  by tabOrder, highest first:   {sequence(actual)}"
    )


def tab_order_problems(report: Path = REPORT) -> list[str]:
    skip = decorative()
    found = []
    for folder, page in visible_pages(report):
        ordered = [
            visual
            for visual in page_visuals(folder)
            if (page["name"], visual["name"]) not in skip
        ]
        if problem := tab_order_problem(page["displayName"], ordered):
            found.append(problem)
    return found


def holds_measure(node) -> bool:
    if isinstance(node, dict):
        return any(
            key in MEASURE_KEYS or holds_measure(value) for key, value in node.items()
        )
    if isinstance(node, list):
        return any(holds_measure(item) for item in node)
    return False


def binds_a_measure(visual: dict) -> bool:
    body = dict(visual["visual"])
    container = dict(body.pop("visualContainerObjects", {}))
    container["general"] = [
        {
            **general,
            "properties": {
                name: value
                for name, value in general.get("properties", {}).items()
                if name != "altText"
            },
        }
        for general in container.get("general", [])
    ]
    return holds_measure(body) or holds_measure(container)


def literal_texts(entries: list[dict]) -> list[str]:
    return [
        entry["properties"]["text"]["expr"]["Literal"]["Value"]
        for entry in entries
        if "Literal" in entry.get("properties", {}).get("text", {}).get("expr", {})
    ]


def static_texts(visual: dict) -> list[str]:
    objects = visual["visual"].get("objects", {})
    container = visual["visual"].get("visualContainerObjects", {})
    texts = [
        run.get("value", "")
        for general in objects.get("general", [])
        for paragraph in general.get("properties", {}).get("paragraphs", [])
        for run in paragraph.get("textRuns", [])
        if not holds_measure(run.get("value"))
    ]
    texts += literal_texts(objects.get("text", []))
    texts += literal_texts(container.get("title", []) + container.get("subTitle", []))
    return texts


def theme_colour(digits: str) -> str:
    rgb = digits[:3] if len(digits) in (3, 4) else digits[:6]
    if len(rgb) == 3:
        rgb = "".join(channel * 2 for channel in rgb)
    return f"#{rgb.upper()}"


def label(page: str, visual: dict) -> str:
    return f"{page}/{visual['name']} ({visual['visual']['visualType']})"


def theme_file(kind: str) -> Path:
    report = load(REPORT / "definition" / "report.json")
    theme = report["themeCollection"][kind]
    found = [
        STATIC / package["name"] / item["path"]
        for package in report["resourcePackages"]
        if package["type"] == theme["type"]
        for item in package["items"]
        if item["name"] == theme["name"]
    ]
    assert len(found) == 1, (
        f"report.json registers {len(found)} files for the {kind} {theme['name']!r}"
    )
    return found[0]


def is_cards(node) -> bool:
    return isinstance(node, list) and all(isinstance(item, dict) for item in node)


def by_selector(cards: list[dict]) -> dict:
    found = {}
    for card in cards:
        found[card.get("$id")] = merged(found.get(card.get("$id"), {}), card)
    return found


def merged(base, custom):
    if isinstance(base, dict) and isinstance(custom, dict):
        return {
            key: merged(base[key], custom[key])
            if key in base and key in custom
            else value
            for key, value in (base | custom).items()
        }
    if is_cards(base) and is_cards(custom):
        return list(merged(by_selector(base), by_selector(custom)).values())
    return custom


def merged_theme() -> dict:
    theme = merged(load(theme_file("baseTheme")), load(theme_file("customTheme")))
    styles = theme.pop("visualStyles", {})
    kinds = {"*"} | {visual["visual"]["visualType"] for _, visual in report_visuals()}
    theme["visualStyles"] = {
        kind: styles[kind] for kind in sorted(kinds) if kind in styles
    }
    return theme


def leaves(node, where: str = ""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from leaves(value, f"{where}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from leaves(value, f"{where}/{index}")
    else:
        yield where, node


def theme_label() -> str:
    return f"{theme_file('baseTheme').name} under {theme_file('customTheme').name}"


def tmdl_name(raw: str) -> str:
    return raw[1:-1].replace("''", "'") if raw.startswith("'") else raw


def measure_folders(tables: Path = MODEL_TABLES) -> dict[tuple[str, str], str]:
    folders: dict[tuple[str, str], str] = {}
    for path in sorted(tables.glob("*.tmdl")):
        table = measure = None
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if match := TMDL_TABLE.match(line):
                table, measure = tmdl_name(match[1]), None
            elif match := TMDL_MEASURE.match(line):
                measure = (table, tmdl_name(match[1]))
                folders[measure] = ""
            elif measure and (match := TMDL_FOLDER.match(line)):
                folders[measure] = match[1]
            elif line.strip() and len(line) - len(line.lstrip("\t")) <= 1:
                measure = None
    return folders


def image_url_fields(tables: Path = MODEL_TABLES) -> set[tuple[str, str]]:
    found = set()
    for path in sorted(tables.glob("*.tmdl")):
        table = field = None
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if match := TMDL_TABLE.match(line):
                table, field = tmdl_name(match[1]), None
            elif match := TMDL_FIELD.match(line):
                field = (table, tmdl_name(match[1]))
            elif field and (match := TMDL_CATEGORY.match(line)):
                if match[1] == IMAGE_URL:
                    found.add(field)
            elif line.strip() and len(line) - len(line.lstrip("\t")) <= 1:
                field = None
    return found


def bound_fields(node) -> set[tuple[str, str]]:
    found = set()
    if isinstance(node, dict):
        expression = node.get("Expression")
        source = expression.get("SourceRef", {}) if isinstance(expression, dict) else {}
        if "Entity" in source and "Property" in node:
            found.add((source["Entity"], node["Property"]))
        for value in node.values():
            found |= bound_fields(value)
    elif isinstance(node, list):
        for item in node:
            found |= bound_fields(item)
    return found


def is_custom_svg_or_html(
    visual: dict, report: Path = REPORT, image_urls: set[tuple[str, str]] = frozenset()
) -> bool:
    return (
        is_custom(visual, report)
        or bool(bound_fields(visual["visual"]) & image_urls)
        or any(
            isinstance(value, str) and SVG_SOURCE.search(value)
            for _, value in leaves(visual["visual"])
        )
    )


def literal(prop) -> str | None:
    if not isinstance(prop, dict):
        return None
    return prop.get("expr", {}).get("Literal", {}).get("Value")


def is_opaque(line: dict) -> bool:
    value = literal(line.get("properties", {}).get("transparency"))
    return isinstance(value, str) and bool(ZERO.fullmatch(value))


def constant_lines(path: Path):
    objects = load(path).get("visual", {}).get("objects", {})
    for name, lines in objects.items():
        if name.lower().endswith(LINE_OBJECT_SUFFIX):
            for line in lines:
                yield name, line


def test_no_pbir_file_starts_with_a_bom():
    found = sorted(
        path.relative_to(ROOT).as_posix()
        for path in REPORT.rglob("*")
        if path.is_file() and starts_with_bom(path)
    )
    assert not found, (
        "files that start with a UTF-8 BOM, which Desktop refuses (write UTF-8 without a BOM):\n"
        + "\n".join(found)
    )


def test_report_opens_on_a_visible_page():
    active = load(PAGES / "pages.json").get("activePageName")
    visible = {page["name"]: page["displayName"] for _, page in visible_pages()}
    assert active in visible, (
        f"pages.json activePageName is {active!r}, not a visible page; use one of {visible}"
    )


def visible_page_problem(names: list[str]) -> str | None:
    if len(names) <= MAX_VISIBLE_PAGES:
        return None
    return f"{len(names)} visible pages, at most {MAX_VISIBLE_PAGES}: {names}"


def bookmark_problem(report: Path = REPORT) -> str | None:
    bookmarks = report / "definition" / "bookmarks"
    if not bookmarks.exists():
        return None
    return f"{bookmarks.relative_to(report).as_posix()} exists: bookmark views count as pages"


def test_at_most_three_visible_pages():
    problem = visible_page_problem([page["displayName"] for _, page in visible_pages()])
    assert problem is None, problem


def test_visible_page_rule_fails_a_fourth_page():
    assert visible_page_problem(REPORT_PAGES) is None
    fourth = [*REPORT_PAGES, "Crossing"]
    assert visible_page_problem(fourth) == f"4 visible pages, at most 3: {fourth}"


def test_a_reader_reaches_exactly_the_three_pages_in_order():
    reached = reachable_pages()
    assert reached == REPORT_PAGES, (
        f"pages a reader reaches, visible or drillthrough, in pages.json order: {reached}; "
        f"Fair Play needs exactly {REPORT_PAGES}"
    )
    problem = bookmark_problem()
    assert problem is None, problem


def test_bookmark_rule_fails_a_bookmarks_folder(tmp_path):
    assert bookmark_problem(tmp_path) is None
    (tmp_path / "definition" / "bookmarks").mkdir(parents=True)
    assert bookmark_problem(tmp_path) == (
        "definition/bookmarks exists: bookmark views count as pages"
    )


def test_every_page_is_1920_by_1080():
    wrong = [
        page["displayName"]
        for _, page in pages()
        if not (is_tooltip_page(page) and page.get("visibility") == HIDDEN)
        and (page["width"], page["height"]) != (PAGE_WIDTH, PAGE_HEIGHT)
    ]
    assert not wrong, (
        f"pages not {PAGE_WIDTH} x {PAGE_HEIGHT} (only hidden tooltip pages may differ): "
        f"{wrong}"
    )


def test_pages_json_holds_the_three_pages_then_the_hidden_planet_card():
    problems = page_set_problems(*page_set())
    assert not problems, (
        f"pages.json must list exactly {REPORT_PAGES} as visible pages, then "
        f"{TOOLTIP_PAGES} as hidden tooltip pages, and no starter page:\n"
        + "\n".join(problems)
    )


def tooltip_problems(
    placed: dict[str, dict], found: dict[str, dict], tooltips: dict[str, str] = TOOLTIPS
) -> list[str]:
    """Each tooltip visual (page/visual in TOOLTIPS: the hit layers of The Census and The
    Shortlist and the two lens tables of The method) is shown and every one of its
    visualTooltip entries opens its tooltip page for the whole visual (no selector)."""
    ids = {page["displayName"]: name for name, page in found.items()}
    problems = []
    for where, tooltip in tooltips.items():
        visual = placed.get(where)
        if visual is None:
            problems.append(f"{where} is on no page")
            continue
        if visual.get("isHidden"):
            problems.append(f"{where} is hidden")
        settings = (
            visual["visual"].get("visualContainerObjects", {}).get("visualTooltip", [])
        )
        expected = {"show": "true", "type": "'Canvas'", "section": f"'{ids[tooltip]}'"}
        for setting in settings or [{}]:
            shown = {
                name: literal(value)
                for name, value in setting.get("properties", {}).items()
            }
            if shown != expected:
                problems.append(
                    f"{where} shows {shown}, not the {tooltip} page {expected}"
                )
            if "selector" in setting:
                problems.append(f"{where} narrows its tooltip to {setting['selector']}")
    return problems


def placed_visuals() -> dict[str, dict]:
    return {f"{page}/{visual['name']}": visual for page, visual in report_visuals()}


def test_every_tooltip_visual_opens_its_tooltip_page():
    _, found = page_set()
    problems = tooltip_problems(placed_visuals(), found)
    assert not problems, "\n".join(problems)


def test_tooltip_rule_fails_the_census_hit_layer_with_its_tooltip_switched_off():
    _, found = page_set()
    placed = copy.deepcopy(placed_visuals())
    where = "e2a0c3n5u5s0000p0001/c3n5u5s00000000v0009"
    entry = placed[where]["visual"]["visualContainerObjects"]["visualTooltip"][0]
    entry["properties"]["show"] = {"expr": {"Literal": {"Value": "false"}}}
    assert [
        problem.split(" shows ")[0] for problem in tooltip_problems(placed, found)
    ] == [where]


def default_tooltips(placed: dict[str, dict], shown: set[str]) -> list[str]:
    """Every visual on the pages named in shown that is not in TOOLTIPS either cannot show a
    tooltip or has its tooltip switched off: Desktop shows its default tooltip, with the
    model's own measure names, wherever the setting is missing."""
    found = []
    for where, container in sorted(placed.items()):
        if where.split("/")[0] not in shown or where in TOOLTIPS:
            continue
        if container["visual"]["visualType"] in NO_TOOLTIP_TYPES:
            continue
        entries = (
            container["visual"]
            .get("visualContainerObjects", {})
            .get("visualTooltip", [])
        )
        off = [
            literal(entry.get("properties", {}).get("show")) == "false"
            for entry in entries
        ]
        if not (off and all(off)):
            found.append(where)
    return found


def visible_page_names() -> set[str]:
    return {page["name"] for _, page in visible_pages()}


def test_no_visual_but_the_tooltip_visuals_shows_a_tooltip_on_any_page():
    left_on = default_tooltips(placed_visuals(), visible_page_names())
    assert not left_on, f"tooltips left on outside TOOLTIPS: {left_on}"


def test_default_tooltip_rule_fails_a_card_with_no_setting_and_a_scatter_switched_on():
    placed = copy.deepcopy(placed_visuals())
    shown = visible_page_names()
    assert default_tooltips(placed, shown) == []
    heading = "e2a0c3n5u5s0000p0001/c3n5u5s00000000v0040"
    hero = "e2a0s4o7r3t0000p0002/22a00000000000000030"
    scatter = "e2a0t3h7t5s0000p0003/3e57c1c1e5000000a001"
    for where in (heading, hero):
        del placed[where]["visual"]["visualContainerObjects"]["visualTooltip"]
    entry = placed[scatter]["visual"]["visualContainerObjects"]["visualTooltip"][0]
    entry["properties"]["show"] = {"expr": {"Literal": {"Value": "true"}}}
    assert default_tooltips(placed, shown) == [heading, hero, scatter]


def test_tooltip_rule_fails_an_unbound_layer_a_hidden_entry_a_selector_and_a_hidden_visual():
    found = {"card": {"displayName": "Planet card"}}
    card = {"show": "true", "type": "'Canvas'", "section": "'card'"}

    def layer(**settings) -> dict:
        properties = {
            name: {"expr": {"Literal": {"Value": value}}}
            for name, value in card.items()
        }
        entry = {"properties": properties, **settings}
        return {"visual": {"visualContainerObjects": {"visualTooltip": [entry]}}}

    placed = {f"p/{name}": layer() for name in "abcd"}
    tooltips = dict.fromkeys(placed, "Planet card")
    assert tooltip_problems(placed, found, tooltips) == []
    del placed["p/a"]["visual"]["visualContainerObjects"]["visualTooltip"]
    off = layer()
    off["visual"]["visualContainerObjects"]["visualTooltip"][0]["properties"][
        "show"
    ] = {"expr": {"Literal": {"Value": "false"}}}
    placed["p/b"] = off
    placed["p/c"] = layer(selector={"metadata": "planted"})
    placed["p/d"]["isHidden"] = True
    assert tooltip_problems(placed, found, tooltips | {"p/e": "Planet card"}) == [
        f"p/a shows {{}}, not the Planet card page {card}",
        f"p/b shows {card | {'show': 'false'}}, not the Planet card page {card}",
        "p/c narrows its tooltip to {'metadata': 'planted'}",
        "p/d is hidden",
        "p/e is on no page",
    ]


def planted_page(name: str, **settings) -> dict:
    return {
        "name": name,
        "displayName": name,
        "width": PAGE_WIDTH,
        "height": PAGE_HEIGHT,
        **settings,
    }


def planted_page_set() -> tuple[list[str], dict[str, dict]]:
    tooltip = {
        "type": TOOLTIP_BINDING,
        "pageBinding": {"name": "planted", "type": TOOLTIP_BINDING},
        "visibility": HIDDEN,
        "width": 480,
        "height": 360,
    }
    found = {name: planted_page(name) for name in REPORT_PAGES}
    found |= {name: planted_page(name, **tooltip) for name in TOOLTIP_PAGES}
    return list(found), found


def test_page_set_rule_passes_the_planned_set_and_fails_each_planted_violation():
    order, found = planted_page_set()
    assert page_set_problems(order, found) == []
    fifth = found | {"Extra": planted_page("Extra")}
    assert any(
        "needs exactly 4" in problem
        for problem in page_set_problems([*order, "Extra"], fifth)
    )
    starter = found | {"Read Me": planted_page("Read Me", visibility=HIDDEN)}
    assert any(
        "Read Me is a starter page" in problem
        for problem in page_set_problems([*order, "Read Me"], starter)
    )
    shown = found | {
        "Planet card": {**found["Planet card"], "visibility": "AlwaysVisible"}
    }
    assert any(
        "Planet card is a tooltip page a reader can see" in problem
        for problem in page_set_problems(order, shown)
    )


def test_page_set_rule_passes_a_drillthrough_landing_and_fails_any_other_binding():
    order, found = planted_page_set()
    name = DRILL_LANDING
    drill = {"name": "planted", "type": DRILL_BINDING}
    landing = {**found[name], "pageBinding": drill}
    assert page_set_problems(order, found | {name: landing}) == []
    untyped = {key: value for key, value in drill.items() if key != "type"}
    failing = {
        "another binding": (
            {**landing, "pageBinding": {**drill, "type": "Planted"}},
            f"{name} may have only a {DRILL_BINDING} page binding; it has Planted",
        ),
        "a binding with no type": (
            {**landing, "pageBinding": untyped},
            f"{name} may have only a {DRILL_BINDING} page binding; it has None",
        ),
        "hidden": ({**landing, "visibility": HIDDEN}, f"{name} must be a visible page"),
        "tooltip": (
            {**landing, "type": TOOLTIP_BINDING},
            f"{name} must be a visible page",
        ),
    }
    for kind, (page, expected) in failing.items():
        problems = page_set_problems(order, found | {name: page})
        assert expected in problems, kind
    census = {**found["The Census"], "pageBinding": drill}
    assert page_set_problems(order, found | {"The Census": census}) == [
        f"The Census must have no page binding; it has {DRILL_BINDING}"
    ]


def test_every_visible_page_has_the_navigator_top_right():
    problems = band_problems(band())
    assert not problems, (
        f"each visible page needs one page navigator ({NAVIGATOR}) at {NAVIGATOR_BOX} "
        "that shows no hidden or tooltip page:\n" + "\n".join(problems)
    )


def planted_navigator(at: tuple, **objects) -> dict:
    x, y, width, height = at
    pill = {"expr": {"Literal": {"Value": NAVIGATOR_SHAPE}}}
    objects.setdefault("shape", [{"properties": {"tileShape": pill}}])
    return {
        "name": NAVIGATOR,
        "position": {"x": x, "y": y, "width": width, "height": height},
        "visual": {"visualType": NAVIGATOR, "objects": objects},
    }


def test_navigator_rule_fails_a_moved_a_missing_and_a_leaking_navigator():
    found = {page: [planted_navigator(NAVIGATOR_BOX)] for page in REPORT_PAGES}
    assert band_problems(found) == []
    moved = (1220, 20, 680, 40)
    shown = {"showTooltipPages": {"expr": {"Literal": {"Value": "true"}}}}
    planted = found | {
        REPORT_PAGES[0]: [planted_navigator(moved)],
        REPORT_PAGES[1]: [],
        REPORT_PAGES[2]: [
            planted_navigator(NAVIGATOR_BOX, pages=[{"properties": shown}], shape=[])
        ],
    }
    assert band_problems(planted) == [
        f"{REPORT_PAGES[0]}: needs one page navigator at {NAVIGATOR_BOX}, has [{moved}]",
        f"{REPORT_PAGES[1]}: needs one page navigator at {NAVIGATOR_BOX}, has []",
        f"{REPORT_PAGES[2]}: the navigator sets ['showTooltipPages'] on",
        f"{REPORT_PAGES[2]}: the navigator's tileShape is None, not {NAVIGATOR_SHAPE}",
    ]


def test_no_report_file_names_the_old_method_page_or_ranking():
    found = sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "report").rglob("*")
        if path.is_file()
        and path.suffix in REPORT_TEXT
        and OLD_NAMES.search(path.read_text(encoding="utf-8-sig"))
    )
    assert not found, (
        'files under report/ that still say "How we decided" or "Our tiers":\n'
        + "\n".join(found)
    )


def test_theme_is_registered():
    report = load(REPORT / "definition" / "report.json")
    theme = report["themeCollection"].get("customTheme", {})
    registered = {
        item["name"]
        for package in report["resourcePackages"]
        if package["type"] == "RegisteredResources"
        for item in package["items"]
        if item["type"] == "CustomTheme"
    }
    assert (
        theme.get("type") == "RegisteredResources" and theme.get("name") in registered
    )
    assert (RESOURCES / theme["name"]).is_file()


def test_every_visible_visual_has_alt_text():
    skip = decorative()
    missing = [
        label(p, v)
        for p, v in visible_visuals()
        if (p, v["name"]) not in skip and not has_alt_text(v)
    ]
    assert not missing, (
        "visuals with no alt text (bind an Alt measure or list in checks/decorative/<page>.json):\n"
        + "\n".join(missing)
    )


def test_every_registered_visual_exports_alt_text_with_a_number():
    exported = load(DAX_RESULTS)["results"]
    entries = registry_entries()
    texts = {
        row[ALT_TEXT_ROW[0]]: row[ALT_TEXT_ROW[1]]
        for entry in entries
        for row in exported.get(entry["id"], [])
        if set(ALT_TEXT_ROW) <= row.keys()
    }
    every_text = bound_texts(entries, exported)
    names = exported_names(exported)
    containers = {
        f"{page['name']}/{visual['name']}": visual
        for folder, page in visible_pages()
        for visual in page_visuals(folder)
    }
    problems = []
    for entry in entries:
        if not entry["visual"]:
            continue
        visual = containers.get(entry["visual"])
        measure = alt_measure(visual) if visual else None
        text = texts.get(measure)
        if visual is None:
            problems.append(f"{entry['id']}: {entry['visual']} is on no visible page")
        elif measure is None:
            problems.append(
                f"{entry['id']}: {entry['visual']} binds no alt-text measure"
            )
        elif text is None:
            problems.append(
                f"{entry['id']}: no registered export has a row with "
                f"{ALT_TEXT_ROW[0]} {measure!r} and its {ALT_TEXT_ROW[1]}"
            )
        else:
            problems += [
                f"{entry['id']}: {measure} names no number outside a planet or star "
                f"name: {shown!r}"
                for shown in dict.fromkeys([text, *every_text.get(measure, [])])
                if not DIGIT.search(without_names(shown, names))
            ]
    assert not problems, (
        "every visual in checks/numbers/ needs its alt text exported, as a row of "
        f"{ALT_TEXT_ROW}, by a registered query, and every exported text of its alt "
        f"measure, in every row of every registered query, naming at least one number "
        f"outside the planet and star names of {NAMES_EXPORT}:\n" + "\n".join(problems)
    )


def alt_literal(visual: dict) -> str | None:
    for general in (
        visual["visual"].get("visualContainerObjects", {}).get("general", [])
    ):
        value = literal(general.get("properties", {}).get("altText"))
        if value is not None:
            return value[1:-1].replace("''", "'")
    return None


def alt_text_problems(
    placed: list[tuple[str, dict]], texts: dict[str, list[str]]
) -> list[str]:
    """Every general entry's alt text: a literal, or every exported text of its measure, under
    MAX_ALT_TEXT characters; any other binding, such as an aggregation, no export can check."""
    problems = []
    for page, visual in placed:
        container = visual["visual"].get("visualContainerObjects", {})
        for general in container.get("general", []):
            expr = general.get("properties", {}).get("altText", {}).get("expr")
            if expr is None:
                continue
            if "Measure" in expr:
                measure = expr["Measure"]["Property"]
                shown = texts.get(measure)
                if not shown:
                    problems.append(f"{label(page, visual)}: no export holds {measure}")
                    continue
            elif "Literal" in expr:
                measure = None
                shown = [expr["Literal"]["Value"][1:-1].replace("''", "'")]
            else:
                problems.append(
                    f"{label(page, visual)}: its alt text is bound to {sorted(expr)}, "
                    "not a measure or a literal"
                )
                continue
            problems += [
                f"{label(page, visual)}: {measure or 'its literal'} reads {len(text)} "
                f"characters: {text!r}"
                for text in shown
                if text is not None and len(text) >= MAX_ALT_TEXT
            ]
    return problems


def test_every_alt_text_on_every_page_is_under_250_characters():
    texts = bound_texts(registry_entries(), load(DAX_RESULTS)["results"])
    problems = alt_text_problems(report_visuals(), texts)
    assert not problems, (
        f"every alt text, literal or every exported text of its measure, must be under "
        f"{MAX_ALT_TEXT} characters:\n" + "\n".join(problems)
    )


def test_alt_text_rule_fails_an_over_long_text():
    texts = bound_texts(registry_entries(), load(DAX_RESULTS)["results"])
    placed = report_visuals()
    assert alt_text_problems(placed, texts) == []
    page, visual = next((p, v) for p, v in placed if alt_measure(v) == PLANTED_ALT)
    long = "6,470 planets found. " * 12
    texts = {**texts, PLANTED_ALT: [*texts[PLANTED_ALT], long]}
    assert alt_text_problems(placed, texts) == [
        f"{label(page, visual)}: {PLANTED_ALT} reads {len(long)} characters: {long!r}"
    ]


def test_dax_binding_reads_table_qualified_measures_and_no_column():
    queries = (
        '"alt_text", [Alt Funnel]',
        '"alt_text", _Measures[Alt Funnel]',
        "\"alt_text\", '_Measures'[Alt Funnel]",
    )
    assert [DAX_BINDING.findall(query) for query in queries] == [
        [("alt_text", "Alt Funnel")]
    ] * 3
    assert DAX_BINDING.findall('"planet", CensusDot[Planet]') == []


def test_alt_text_rule_fails_a_second_long_entry_and_an_aggregation():
    texts = bound_texts(registry_entries(), load(DAX_RESULTS)["results"])
    placed = copy.deepcopy(report_visuals())
    measures = [alt_measure(visual) for _, visual in placed]
    funnel = measures.index(PLANTED_ALT)
    other = next(i for i, m in enumerate(measures) if m not in (None, PLANTED_ALT))
    long = "6,470 planets found. " * 12
    general = placed[funnel][1]["visual"]["visualContainerObjects"]["general"]
    general.append(
        {"properties": {"altText": {"expr": {"Literal": {"Value": f"'{long}'"}}}}}
    )
    for entry in placed[other][1]["visual"]["visualContainerObjects"]["general"]:
        if "altText" in entry.get("properties", {}):
            entry["properties"]["altText"]["expr"] = {
                "Aggregation": {"Expression": {}, "Function": 0}
            }
    expected = {
        funnel: f"{label(*placed[funnel])}: its literal reads {len(long)} characters: "
        + repr(long),
        other: f"{label(*placed[other])}: its alt text is bound to ['Aggregation'], "
        + "not a measure or a literal",
    }
    assert alt_text_problems(placed, texts) == [expected[i] for i in sorted(expected)]


def test_every_visible_visual_is_in_tab_order():
    skip = decorative()
    missing = [
        label(p, v)
        for p, v in visible_visuals()
        if (p, v["name"]) not in skip and (tab_order(v) is None or tab_order(v) < 1)
    ]
    assert not missing, (
        "visuals with no positive tab-order position (number from 1 up):\n"
        + "\n".join(missing)
    )


def test_decorative_layers_sit_out_of_tab_order():
    layers = decorative()
    in_order = [
        label(p, v)
        for p, v in visible_visuals()
        if (p, v["name"]) in layers and (tab_order(v) is None or tab_order(v) >= 0)
    ]
    assert not in_order, (
        "decorative layers in tab order or with no tabOrder (set a negative tabOrder):\n"
        + "\n".join(in_order)
    )


def test_tab_order_follows_the_reading_order_of_each_page():
    problems = tab_order_problems()
    assert not problems, (
        "tab order must follow each page's reading order, a recursive XY-cut of its "
        "non-decorative visuals (hidden ones included): top part before bottom, else "
        "left before right. Power BI tabs from the highest tabOrder down, so number "
        "the visuals in reading order from the highest tabOrder down:\n"
        + "\n".join(problems)
    )


def test_tab_order_rule_fails_two_swapped_visuals():
    def placed(name: str, x: int, y: int, order: int) -> dict:
        return {
            "name": name,
            "position": {
                "x": x,
                "y": y,
                "width": 100,
                "height": 100,
                "tabOrder": order,
            },
            "visual": {"visualType": "textbox"},
        }

    page = [
        placed("left", 0, 0, 3),
        placed("right", 120, 0, 2),
        placed("below", 0, 120, 1),
    ]
    assert tab_order_problem("Planted", page) is None
    page[0]["position"]["tabOrder"], page[1]["position"]["tabOrder"] = 2, 3
    problem = tab_order_problem("Planted", page)
    assert problem and problem.startswith("Planted:"), problem


def test_tab_order_rule_fails_two_layers_of_one_box_out_of_stacking_order():
    def layer(name: str, z: int, order: int) -> dict:
        return {
            "name": name,
            "position": {
                "x": 0,
                "y": 0,
                "z": z,
                "width": 100,
                "height": 100,
                "tabOrder": order,
            },
            "visual": {"visualType": "scatterChart"},
        }

    page = [layer("top", 6000, 1), layer("bottom", 2000, 2)]
    assert tab_order_problem("Planted", page) is None
    page[0]["position"]["tabOrder"], page[1]["position"]["tabOrder"] = 2, 1
    problem = tab_order_problem("Planted", page)
    assert problem and problem.startswith("Planted:"), problem


def test_decorative_entries_name_real_visuals():
    present = {(p, v["name"]) for p, v in visible_visuals()}
    stale = sorted(decorative() - present)
    assert not stale, f"checks/decorative/ names visuals not on a visible page: {stale}"


def assert_built_in_share(report: Path) -> None:
    found = [visual for _, visual in visible_visuals(report)]
    custom = [visual for visual in found if is_custom(visual, report)]
    if found:
        share = 1 - len(custom) / len(found)
        assert share >= MIN_BUILT_IN_SHARE, (
            f"built-in share {share:.0%}, needs {MIN_BUILT_IN_SHARE:.0%}"
        )


def image_column_widths(
    visual: dict, image_urls: set[tuple[str, str]]
) -> list[float] | None:
    """The widths of a table's image columns, or None when the visual is not a table whose every bound field is plain or an image column with a set width."""
    if visual["visual"]["visualType"] not in TABLE_TYPES or is_custom(visual):
        return None
    widths = {
        entry.get("selector", {}).get("metadata"): literal(
            entry.get("properties", {}).get("value")
        )
        for entry in visual["visual"].get("objects", {}).get("columnWidth", [])
    }
    images = [
        f"{entity}.{field}"
        for entity, field in bound_fields(visual["visual"]) & image_urls
    ]
    if any(
        isinstance(value, str) and SVG_SOURCE.search(value)
        for _, value in leaves(visual["visual"])
    ) or not all(isinstance(widths.get(name), str) for name in images):
        return None
    return [float(widths[name].rstrip("D")) for name in images]


def svg_area(visual: dict, image_urls: set[tuple[str, str]]) -> float:
    """The area a custom, SVG or HTML visual covers: a table's image columns only, else its whole box."""
    height = visual["position"]["height"]
    widths = image_column_widths(visual, image_urls)
    if widths is None:
        return visual["position"]["width"] * height
    return min(sum(widths), visual["position"]["width"]) * height


def assert_custom_visuals_under_half(
    report: Path, image_urls: set[tuple[str, str]] | None = None
) -> None:
    image_urls = image_url_fields() if image_urls is None else image_urls
    for folder, page in visible_pages(report):
        found = visuals(folder)
        custom = [
            visual
            for visual in found
            if is_custom_svg_or_html(visual, report, image_urls)
        ]
        area = sum(svg_area(v, image_urls) for v in custom) / (PAGE_WIDTH * PAGE_HEIGHT)
        assert len(custom) * 2 < len(found) or not custom, (
            f"{page['displayName']}: {len(custom)} of {len(found)} visuals "
            "are custom, SVG or HTML"
        )
        assert area < 0.5, (
            f"{page['displayName']}: custom, SVG or HTML visuals cover {area:.0%} of the page"
        )


def test_built_in_share_at_least_three_quarters():
    assert_built_in_share(REPORT)


def test_custom_visuals_under_half_of_each_page():
    assert_custom_visuals_under_half(REPORT)


def custom_visual_problems(
    report: dict, placed: list[tuple[str, dict]], files: list[str]
) -> list[str]:
    public = {name.lower() for name in report.get("publicCustomVisuals", [])}
    problems = [
        f"report.json lists the custom visual package {package['name']}"
        for package in report.get("resourcePackages", [])
        if str(package.get("type", "")).lower() == "customvisual"
    ]
    problems += [
        f"report.json holds {key}"
        for key in ("publicCustomVisuals", "customVisuals")
        if key in report
    ]
    for page, visual in placed:
        kind = visual["visual"]["visualType"]
        if CUSTOM_VISUAL_TYPE.match(kind) or kind.lower() in public:
            problems.append(f"{label(page, visual)} is a custom visual")
        elif kind not in BUILT_IN_VISUALS:
            problems.append(
                f"{label(page, visual)} is not a built-in type the report uses"
            )
    problems += [
        f"{path} is a custom visual file"
        for path in files
        if ".pbiviz" in path.rsplit("/", 1)[-1].lower()
        or "customvisuals" in path.lower().split("/")
    ]
    return problems


def report_visuals(report: Path = REPORT) -> list[tuple[str, dict]]:
    return [
        (page["name"], visual)
        for folder, page in pages(report)
        for visual in page_visuals(folder)
    ]


def report_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "report").rglob("*")
        if path.is_file()
    )


def test_the_report_holds_no_custom_visual():
    report = load(REPORT / "definition" / "report.json")
    problems = custom_visual_problems(report, report_visuals(), report_files())
    assert not problems, "every visual must be built-in:\n" + "\n".join(problems)


def test_custom_visual_rule_fails_a_planted_custom_visual():
    report = load(REPORT / "definition" / "report.json")
    placed, files = report_visuals(), report_files()
    assert custom_visual_problems(report, placed, files) == []
    back = copy.deepcopy(report)
    back["resourcePackages"].append({"name": PLANTED_VISUAL, "type": "CustomVisual"})
    back["publicCustomVisuals"] = [PLANTED_VISUAL]
    back["customVisuals"] = []
    page, visual = copy.deepcopy(placed[0])
    visual["visual"]["visualType"] = PLANTED_VISUAL
    renamed = copy.deepcopy(placed[0])
    renamed[1]["visual"]["visualType"] = "radarChart"
    package = f"report/SecondEarth.Report/CustomVisuals/{PLANTED_VISUAL}/package.json"
    problems = custom_visual_problems(
        back, [*placed, (page, visual), renamed], [*files, package]
    )
    assert problems == [
        f"report.json lists the custom visual package {PLANTED_VISUAL}",
        "report.json holds publicCustomVisuals",
        "report.json holds customVisuals",
        f"{label(page, visual)} is a custom visual",
        f"{label(*renamed)} is not a built-in type the report uses",
        f"{package} is a custom visual file",
    ]


def test_custom_visual_rule_ignores_case():
    report = load(REPORT / "definition" / "report.json")
    placed, files = report_visuals(), report_files()
    back = copy.deepcopy(report)
    back["resourcePackages"].append({"name": "planted", "type": "customVisual"})
    back["publicCustomVisuals"] = ["plantedradar"]
    page, visual = copy.deepcopy(placed[0])
    visual["visual"]["visualType"] = "PlantedRadar"
    folder = "report/SecondEarth.Report/customvisuals/planted/package.json"
    package = "report/SecondEarth.Report/StaticResources/Planted.PBIVIZ"
    problems = custom_visual_problems(
        back, [*placed, (page, visual)], [*files, folder, package]
    )
    assert problems == [
        "report.json lists the custom visual package planted",
        "report.json holds publicCustomVisuals",
        f"{label(page, visual)} is a custom visual",
        f"{folder} is a custom visual file",
        f"{package} is a custom visual file",
    ]


def planted_table(widths: dict[str, str]) -> dict:
    fields = [("_Measures", "Plain"), ("_Measures", "Bar")]
    return {
        "name": "planted",
        "position": {"x": 0, "y": 0, "width": 1000, "height": 500},
        "visual": {
            "visualType": "tableEx",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": {
                                    "Measure": {
                                        "Expression": {"SourceRef": {"Entity": entity}},
                                        "Property": name,
                                    }
                                }
                            }
                            for entity, name in fields
                        ]
                    }
                }
            },
            "objects": {
                "columnWidth": [
                    {
                        "properties": {
                            "value": {"expr": {"Literal": {"Value": value}}}
                        },
                        "selector": {"metadata": name},
                    }
                    for name, value in widths.items()
                ]
            },
        },
    }


def test_svg_area_counts_a_tables_image_column_and_the_whole_box_otherwise():
    images = {("_Measures", "Bar")}
    sized = planted_table({"_Measures.Plain": "300D", "_Measures.Bar": "400D"})
    assert svg_area(sized, images) == 400 * 500
    unsized = planted_table({"_Measures.Plain": "300D"})
    assert svg_area(unsized, images) == 1000 * 500
    custom = planted_table({"_Measures.Bar": "400D"})
    custom["visual"]["visualType"] = PLANTED_VISUAL
    assert svg_area(custom, images) == 1000 * 500


def test_every_hex_comes_from_theme_roles():
    files = [theme_file("customTheme"), PAGES / "pages.json"]
    files += [path for folder, _ in pages() for path in sorted(folder.rglob("*.json"))]
    texts = {
        path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
        for path in files
    }
    texts |= {
        f"{theme_label()} {where}": value
        for where, value in leaves(merged_theme())
        if isinstance(value, str)
    }
    stray = stray_hexes(texts, role_colours())
    assert not stray, "colours not in theme/roles.json:\n" + "\n".join(stray)


def model_texts(definition: Path = MODEL_DEFINITION) -> dict[str, str]:
    """Each TMDL file's text, split so each measure's lines, its description included, sit
    under the measure's name."""
    texts: dict[str, str] = {}
    for path in sorted(definition.rglob("*.tmdl")):
        name = path.relative_to(definition).as_posix()
        where = name
        description: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("\t///"):
                description.append(line)
                continue
            if match := TMDL_MEASURE.match(line):
                where = f"{name} measure {match.group(1)}"
            texts[where] = texts.get(where, "") + "\n".join([*description, line]) + "\n"
            description = []
    return texts


def test_every_hex_in_the_model_comes_from_theme_roles():
    stray = stray_hexes(model_texts(), role_colours())
    assert not stray, "model colours not in theme/roles.json:\n" + "\n".join(stray)


def test_model_hex_rule_fails_a_measure_drawing_a_colour_outside_the_roles(tmp_path):
    tables = tmp_path / "tables"
    tables.mkdir()
    (tables / "Planted.tmdl").write_text(
        "table Planted\n\n"
        "\t/// An ink bar\n"
        "\tmeasure 'Planted Ink' = \"fill='%23111111'\"\n\n"
        "\t/// A bar in a colour no role holds, #123456\n"
        "\tmeasure 'Planted Bar' = \"fill='%23123456'\"\n",
        encoding="utf-8",
    )
    assert stray_hexes(model_texts(tmp_path), role_colours()) == [
        "tables/Planted.tmdl measure 'Planted Bar': #123456 (#123456)",
        "tables/Planted.tmdl measure 'Planted Bar': #123456 (#123456)",
    ]


def test_hex_rule_fails_a_colour_outside_the_roles():
    roles = role_colours()
    green = load(ROOT / "theme" / "roles.json")["roles"]["habitable green"]
    assert stray_hexes({"planted": f"'{green}' and '{green}00'"}, roles) == []
    assert stray_hexes({"planted": "'#123456'"}, roles) == [
        "planted: #123456 (#123456)"
    ]
    old_accent = "#0A6B5C"
    assert stray_hexes({"planted": f"'{old_accent}'"}, roles) == [
        f"planted: {old_accent} ({old_accent})"
    ]


def test_theme_text_is_at_least_12_pt():
    small = [
        f"{theme_label()} {where}: {value}"
        for where, value in leaves(merged_theme())
        if where.rsplit("/", 1)[-1].lower().endswith("fontsize")
        and isinstance(value, (int, float))
        and value < MIN_FONT_SIZE
    ]
    assert not small, (
        f"font sizes under {MIN_FONT_SIZE} pt (override them in the custom theme):\n"
        + "\n".join(small)
    )


def point_size(entries: list[dict], name: str) -> float | None:
    sizes = [
        float(value.rstrip("DL"))
        for entry in entries
        if (value := literal(entry.get("properties", {}).get(name)))
    ]
    return max(sizes) if sizes else None


def shows(entries: list[dict]) -> bool:
    return all(
        literal(entry.get("properties", {}).get("show")) != "false" for entry in entries
    )


def card_height_needed(visual: dict) -> tuple[float, int] | None:
    """The height in pixels one row of a card needs, and its row count. A Segoe UI line box is
    1.33 em, its baseline 1.079 em down, g, j and y reach 0.235 em under it and d and l
    0.740 em over it. A row aligned to the top needs the baseline and the descent, one
    aligned to the bottom the line box less the room over the tallest letter, and a centred
    one twice the baseline and descent less the line box; a label under the value adds its
    whole line box."""
    objects = visual["visual"].get("objects", {})
    if visual["visual"]["visualType"] == "card":
        value = point_size(objects.get("labels", []), "fontSize")
        labels = objects.get("categoryLabels", [])
        alignment, rows = "'middle'", 1
    else:
        value = point_size(objects.get("value", []), "fontSize")
        labels = objects.get("label", [])
        layout = objects.get("layout", [{}])[0].get("properties", {})
        alignment = literal(layout.get("alignment")) or "'middle'"
        rows = int((literal(layout.get("rowCount")) or "1L").rstrip("L"))
    if value is None:
        return None
    em = value * PX_PER_PT
    needed = {
        "'top'": SEGOE_BASELINE + SEGOE_DESCENT,
        "'bottom'": SEGOE_LINE - SEGOE_BASELINE + SEGOE_ASCENT,
    }.get(alignment, 2 * (SEGOE_BASELINE + SEGOE_DESCENT) - SEGOE_LINE) * em
    if shows(labels):
        label_pt = point_size(labels, "fontSize") or CARD_LABEL_PT
        needed += SEGOE_LINE * label_pt * PX_PER_PT
    return needed, rows


def card_height_problems(visuals: list[tuple[str, dict]]) -> list[str]:
    problems = []
    for page, visual in visuals:
        if visual["visual"]["visualType"] not in CARD_TYPES:
            continue
        found = card_height_needed(visual)
        if found is None:
            problems.append(f"{label(page, visual)} sets no font size")
            continue
        needed, rows = found
        height = visual["position"]["height"] / rows
        if height < needed:
            problems.append(
                f"{label(page, visual)}: {height:g} px a row, its text needs {needed:.1f}"
            )
    return problems


def test_every_card_is_tall_enough_for_its_text_on_every_page():
    problems = card_height_problems(report_visuals())
    assert not problems, "\n".join(problems)


def test_card_height_rule_fails_the_census_heading_and_slice_name_at_their_old_heights():
    visuals = copy.deepcopy(report_visuals())
    old = {"c3n5u5s00000000v0040": 34, "c3n5u5s00000000v0012": 26}
    for _, visual in visuals:
        if visual["name"] in old:
            visual["position"]["height"] = old[visual["name"]]
    census = "e2a0c3n5u5s0000p0001"
    assert card_height_problems(visuals) == [
        f"{census}/c3n5u5s00000000v0012 (cardVisual): 26 px a row, its text needs 27.7",
        f"{census}/c3n5u5s00000000v0040 (cardVisual): 34 px a row, its text needs 38.1",
    ]


def test_every_constant_line_is_opaque():
    files = sorted(PAGES.rglob("visual.json"))
    faint = [
        f"{path.relative_to(ROOT).as_posix()}: {name} "
        f"{literal(line.get('properties', {}).get('displayName'))}"
        for path in files
        for name, line in constant_lines(path)
        if not is_opaque(line)
    ]
    assert not faint, (
        "constant lines that do not set transparency to 0 (Desktop draws them at 50%, "
        "under the 3:1 contrast every chart mark needs):\n" + "\n".join(faint)
    )


def stray_static_digits(
    placed: list[tuple[str, dict]], allowed: dict[str, set[str]]
) -> list[str]:
    return [
        f"{label(page, visual)}: {number}"
        for page, visual in placed
        for text in static_texts(visual)
        for number in NUMBER.findall(text)
        if number not in allowed.get(page, set())
    ]


def test_static_text_digits_come_from_each_pages_allowlist():
    stray = stray_static_digits(visible_visuals(), static_text_allowed())
    assert not stray, (
        "digits in static text not in its page's checks/static_text/<page>.json:\n"
        + "\n".join(stray)
    )


def test_static_text_rule_fails_a_number_allowed_only_on_another_page():
    runs = [{"value": "Rocky: 0.5 to 1.6"}]
    general = [{"properties": {"paragraphs": [{"textRuns": runs}]}}]
    box_ = {
        "name": "planted",
        "visual": {"visualType": "textbox", "objects": {"general": general}},
    }
    allowed = {"three": {"0.5", "1.6"}, "census": {"4"}}
    assert stray_static_digits([("three", box_)], allowed) == []
    assert stray_static_digits([("census", box_)], allowed) == [
        "census/planted (textbox): 0.5",
        "census/planted (textbox): 1.6",
    ]


def test_static_text_lint_skips_a_measure_run_and_fails_a_literal_run():
    measure = {"expr": {"Measure": {"Property": "Missing Line"}}}
    literal = {"expr": {"Literal": {"Value": "'999'"}}}

    def text_box(value) -> dict:
        runs = [{"value": "Plain words"}, {"value": value}]
        paragraphs = [{"textRuns": runs}]
        general = [{"properties": {"paragraphs": paragraphs}}]
        return {"visual": {"objects": {"general": general}}}

    assert static_texts(text_box(measure)) == ["Plain words"]
    with pytest.raises(TypeError):
        [NUMBER.findall(text) for text in static_texts(text_box(literal))]


def test_every_visible_data_visual_is_registered():
    registered = {entry["visual"] for entry in registry_entries() if entry["visual"]}
    skip = decorative()
    unregistered = [
        label(p, v)
        for p, v in visible_visuals()
        if (v["visual"].get("query", {}).get("queryState") or binds_a_measure(v))
        and (p, v["name"]) not in skip
        and f"{p}/{v['name']}" not in registered
    ]
    assert not unregistered, (
        "data visuals or measure-bound text with no entry in checks/numbers/<page>.json:\n"
        + "\n".join(unregistered)
    )


ROUTE_TOOLTIP = "'Ctrl+click in Power BI Desktop'"
ROUTE_TOOLTIP_PROPERTY = {
    "'Drillthrough'": "enabledTooltip",
    "'PageNavigation'": "tooltip",
}


def route_tooltip_problems(named: list[tuple[str, dict]]) -> list[str]:
    """Each route button, a button whose link drills through or opens a page, that does not
    show the Ctrl+click tooltip in the property Desktop 2.160 shows on hover for its link type: a
    drillthrough reads enabledTooltip (kept as written by a Desktop Save As), a page navigation
    reads tooltip, and with neither Desktop shows its own "CTRL+click" text."""
    problems = []
    for where, container in named:
        links = (
            container["visual"].get("visualContainerObjects", {}).get("visualLink", [])
        )
        for link in links:
            properties = link.get("properties", {})
            kind = literal(properties.get("type"))
            if kind not in ROUTE_TOOLTIP_PROPERTY:
                continue
            name = ROUTE_TOOLTIP_PROPERTY[kind]
            shown = literal(properties.get(name))
            if shown != ROUTE_TOOLTIP:
                problems.append(
                    f"{where}: {kind} link's {name} is {shown}, not {ROUTE_TOOLTIP}"
                )
    return problems


def route_buttons() -> list[tuple[str, dict]]:
    found = [
        (label(folder.name, visual), visual)
        for folder, _ in pages()
        for visual in page_visuals(folder)
    ]
    return [
        (where, container)
        for where, container in found
        if container["visual"].get("visualContainerObjects", {}).get("visualLink")
    ]


def test_every_route_button_shows_the_ctrl_click_tooltip():
    buttons = route_buttons()
    assert buttons
    problems = route_tooltip_problems(buttons)
    assert not problems, "\n".join(problems)


def test_route_tooltip_rule_fails_a_missing_tooltip_and_one_in_the_wrong_property():
    button = next(
        copy.deepcopy(container)
        for _, container in route_buttons()
        if literal(
            container["visual"]["visualContainerObjects"]["visualLink"][0]
            .get("properties", {})
            .get("type")
        )
        == "'Drillthrough'"
    )
    bare = copy.deepcopy(button)
    link = bare["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]
    del link["enabledTooltip"]
    navigation = copy.deepcopy(button)
    link = navigation["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]
    link["type"] = {"expr": {"Literal": {"Value": "'PageNavigation'"}}}
    assert route_tooltip_problems([("bare", bare), ("navigation", navigation)]) == [
        f"bare: 'Drillthrough' link's enabledTooltip is None, not {ROUTE_TOOLTIP}",
        f"navigation: 'PageNavigation' link's tooltip is None, not {ROUTE_TOOLTIP}",
    ]
