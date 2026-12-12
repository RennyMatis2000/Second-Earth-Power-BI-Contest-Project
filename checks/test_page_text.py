import copy
import itertools
import re
import sys

from recount import registry_entries
from test_report_lint import (
    ALT_TEXT_ROW,
    CHECKS,
    DAX_BINDING,
    NAVIGATOR,
    REPORT_PAGES,
    alt_literal,
    box,
    decorative,
    literal,
    load,
    page_visuals,
    pages,
    visible_pages,
    visuals,
)
from write_results import DAX_RESULTS

BUTTON_SLICER = "advancedSlicerVisual"
LIMITS = {
    "The Census": 217,
    "The Shortlist": 242,
    "The method": 228,
}
SOURCE_LINE = "NASA Exoplanet Archive, 15 Nov 2026. Zone edges: Kopparapu et al. 2014."
TITLE = "Find Us a Second Earth"
WORD = re.compile(r"\S*[^\W_]\S*")
RULES = {
    "first person": re.compile(
        r"\b(?:we|our|ours|ourselves|us|i|me|my)\b", re.IGNORECASE
    ),
    "meta text": re.compile(
        r"\bhow we decided\b|\bour tiers\b|\bTODO\b|\bTBD\b",
        re.IGNORECASE,
    ),
    "statistics term": re.compile(
        r"\bsplit[ -]normal\b|\bone-sigma\b|\bsigma\b|σ|\bM sin i\b"
        r"|(?<![\d.,])100(?:\.0+)?\s*%",
        re.IGNORECASE,
    ),
}
IMAGE_DATA = "data:image/"
LINE_SUFFIX = "referenceline"
FOOTER_FORMULA = ("The method", "12957d9cb5d16688fabe")
CARD_LABELS = ["found", "rocky-sized", "in the zone (any size)", "both"]


def words(text) -> int:
    return len(WORD.findall("" if text is None else str(text)))


def shown(entries: list[dict]) -> bool:
    return "false" not in [
        literal(entry.get("properties", {}).get("show")) for entry in entries
    ]


def unquoted(value: str) -> str:
    return value[1:-1].replace("''", "'") if value.startswith("'") else value


def slot(expr: dict) -> tuple[str, str] | None:
    if "Measure" in expr:
        return "measure", expr["Measure"]["Property"]
    if (value := expr.get("Literal", {}).get("Value")) is not None:
        return "literal", unquoted(value)
    return None


def text_of(entry: dict) -> tuple[str, str] | None:
    return slot(entry.get("properties", {}).get("text", {}).get("expr", {}))


def run_slots(visual: dict) -> list[tuple[str, str]]:
    """A paragraph's literal runs joined into one text, a bound run standing as a space in it,
    so a word or phrase split across runs reads whole; each bound run is a slot of its own."""
    found = []
    for general in visual["visual"].get("objects", {}).get("general", []):
        for paragraph in general.get("properties", {}).get("paragraphs", []):
            parts = []
            for run in paragraph.get("textRuns", []):
                value = run.get("value")
                if isinstance(value, str):
                    parts.append(value)
                    continue
                parts.append(" ")
                if isinstance(value, dict) and (item := slot(value.get("expr", {}))):
                    found.append(item)
            if "".join(parts).strip():
                found.append(("literal", "".join(parts)))
    return found


def shape_slots(visual: dict) -> list[tuple[str, str]]:
    entries = visual["visual"].get("objects", {}).get("text", [])
    if not shown(entries):
        return []
    return [item for entry in entries if (item := text_of(entry))]


def for_projection(entries: list[dict], ref: str) -> list[dict]:
    """The card entries that apply to one projection: its own selector's entry first, then the
    entry for every projection (selector id default, or none)."""
    own = [e for e in entries if e.get("selector", {}).get("metadata") == ref]
    every = [
        e
        for e in entries
        if e.get("selector", {}).get("id", "default") == "default"
        and "metadata" not in e.get("selector", {})
    ]
    return own + every


def first_property(entries: list[dict], name: str):
    return next(
        (e["properties"][name] for e in entries if name in e.get("properties", {})),
        None,
    )


def card_slots(visual: dict) -> list[tuple[str, str]]:
    """A card's values, and the label of each projection unless its own entry or the default
    one hides it. A card with no label object shows every label: Power BI's card draws one by
    default (the base theme's label entry sets its place and font, not show false), reading the
    projection's display name, or its field's name."""
    if visual["visual"]["visualType"] != "cardVisual":
        return []
    objects = visual["visual"].get("objects", {})
    projections = visual["visual"]["query"]["queryState"]["Data"]["projections"]
    found = []
    if shown(objects.get("value", [])):
        found += [
            ("measure", projection["field"]["Measure"]["Property"])
            for projection in projections
            if "Measure" in projection["field"]
        ]
    labels = objects.get("label", [])
    for projection in projections:
        entries = for_projection(labels, projection["queryRef"])
        if literal(first_property(entries, "show")) == "false":
            continue
        text = first_property(entries, "text")
        name = projection.get("displayName") or projection["queryRef"].split(".", 1)[-1]
        found.append(slot(text.get("expr", {})) if text else ("literal", name))
    return found


def label_slots(visual: dict) -> list[tuple[str, str]]:
    """Custom data-label text, a sentence drawn at each data point: the dynamicLabelValue of a
    series whose labels are on and set to dynamic labels. A measure's labels show every row of
    its export at once; plain numeric data labels are left out, as table cells are."""
    entries = visual["visual"].get("objects", {}).get("labels", [])
    every = [e for e in entries if "selector" not in e]
    if "true" not in [literal(e.get("properties", {}).get("show")) for e in every]:
        return []

    def series(name: str) -> list[dict]:
        return [e for e in entries if e.get("selector", {}).get("metadata") == name]

    found = []
    for entry in entries:
        expr = entry.get("properties", {}).get("dynamicLabelValue", {}).get("expr", {})
        name = entry.get("selector", {}).get("metadata")
        settings = series(name) + every if name else every
        if (
            (item := slot(expr))
            and literal(first_property(settings, "showSeries")) != "false"
            and literal(first_property(settings, "showDynamicLabels")) == "true"
        ):
            found.append(("labels", item[1]) if item[0] == "measure" else item)
    return found


def heading_slots(visual: dict) -> list[tuple[str, str]]:
    container = visual["visual"].get("visualContainerObjects", {})
    found = []
    for kind in ("title", "subTitle"):
        entries = container.get(kind, [])
        switched = [literal(e.get("properties", {}).get("show")) for e in entries]
        if entries and shown(entries) and (kind == "title" or "true" in switched):
            found += [item for entry in entries if (item := text_of(entry))]
    return found


def line_slots(visual: dict) -> list[tuple[str, str]]:
    return [
        ("literal", unquoted(literal(line["properties"]["displayName"])))
        for name, lines in visual["visual"].get("objects", {}).items()
        if name.lower().endswith(LINE_SUFFIX)
        for line in lines
        if literal(line.get("properties", {}).get("dataLabelShow")) == "true"
        and literal(line["properties"].get("displayName"))
    ]


def registered_rows(page: str, visual: dict) -> list[dict]:
    exported = load(DAX_RESULTS)["results"]
    return [
        row
        for entry in registry_entries()
        if entry["visual"] == f"{page}/{visual['name']}"
        for row in exported.get(entry["id"], [])
    ]


def slicer_columns(visual: dict) -> list[str]:
    return [
        projection["field"]["Column"]["Property"]
        for role in visual["visual"].get("query", {}).get("queryState", {}).values()
        for projection in role["projections"]
        if "Column" in projection["field"]
    ]


def control_slots(page: str, visual: dict) -> list[tuple[str, str]]:
    """A navigator shows each visible page's name; a button slicer shows one label per row of
    its column, read from the export its page registers for it."""
    kind = visual["visual"]["visualType"]
    if kind == NAVIGATOR:
        return [("literal", found["displayName"]) for _, found in visible_pages()]
    if kind != BUTTON_SLICER:
        return []
    columns = slicer_columns(visual)
    return [
        ("literal", row[column])
        for row in registered_rows(page, visual)
        for column in columns
        if column in row
    ]


def unexported_slicer_problems(page: str, placed: list[dict]) -> list[str]:
    """A button slicer whose labels no registered export lists would add no words to its page."""
    return [
        f"{page}/{visual['name']}: no registered export lists the labels of "
        f"{slicer_columns(visual)}"
        for visual in placed
        if visual["visual"]["visualType"] == BUTTON_SLICER
        and not control_slots(page, visual)
    ]


def slots(page: str, visual: dict) -> list[tuple[str, str]]:
    return (
        run_slots(visual)
        + shape_slots(visual)
        + card_slots(visual)
        + label_slots(visual)
        + heading_slots(visual)
        + line_slots(visual)
        + control_slots(page, visual)
    )


def overlay_boxes(
    page: str, placed: list[dict], faded: set[str] | None = None
) -> set[tuple]:
    """The boxes a decorative layer shares with another visual, where the layers draw over one
    another and a reader sees their shared text once."""
    if faded is None:
        faded = {visual for page_id, visual in decorative() if page_id == page}
    return {
        box(layer)
        for layer in placed
        if layer["name"] in faded
        and any(box(other) == box(layer) for other in placed if other is not layer)
    }


def grouped_slots(
    page: str, placed: list[dict], faded: set[str] | None = None
) -> list[tuple[str, str]]:
    """Every visual's slots, a text repeated within one visual or across the layers of one
    overlay box counted once; the same text in two distinct visuals is drawn, and read, twice."""
    overlays = overlay_boxes(page, placed, faded)
    groups: dict[object, dict] = {}
    for visual in placed:
        key = box(visual) if box(visual) in overlays else visual["name"]
        groups.setdefault(key, {}).update(dict.fromkeys(slots(page, visual)))
    return [item for group in groups.values() for item in group]


def page_slots(folder, page: dict) -> list[tuple[str, str]]:
    return grouped_slots(page["name"], visuals(folder))


def exported_texts() -> dict[str, list[tuple[dict, object]]]:
    exported = load(DAX_RESULTS)["results"]
    found: dict[str, list[tuple[dict, object]]] = {}
    for entry in registry_entries():
        query = (CHECKS / "dax" / entry["dax"]).read_text(encoding="utf-8-sig")
        bindings = DAX_BINDING.findall(query)
        bound = {column for column, _ in bindings} | {ALT_TEXT_ROW[0]}
        for row in exported.get(entry["id"], []):
            state = {
                key: value
                for key, value in row.items()
                if key not in bound and isinstance(value, str)
            }
            for column, measure in bindings:
                if column in row and row.get(ALT_TEXT_ROW[0], measure) == measure:
                    found.setdefault(measure, []).append((state, row[column]))
    return found


def page_states(
    measures: list[str], texts: dict[str, list[tuple[dict, object]]]
) -> list[dict]:
    """Every combination of the export states (the string columns a measure's rows vary by)
    that the page's measures read."""
    states: dict[str, dict] = {}
    for measure in measures:
        for state, _ in texts.get(measure, []):
            for key, value in state.items():
                states.setdefault(key, {})[value] = None
    return [dict(zip(states, values)) for values in itertools.product(*states.values())]


def in_state(state: dict, chosen: dict) -> bool:
    return all(chosen.get(key, value) == value for key, value in state.items())


def word_count(
    items: list[tuple[str, str]], texts: dict[str, list[tuple[dict, object]]]
) -> tuple[int, list[str]]:
    """The page's most words in any state: its literal texts, the longest text each measure
    shows in that state, and every row of each data-label measure, drawn together."""
    measures = [value for kind, value in items if kind == "measure"]
    labels = [value for kind, value in items if kind == "labels"]
    missing = [measure for measure in measures + labels if not texts.get(measure)]
    fixed = sum(words(value) for kind, value in items if kind == "literal")
    fixed += sum(words(text) for label in labels for _, text in texts.get(label, []))
    most = fixed
    for chosen in page_states(measures, texts):
        total = fixed
        for measure in measures:
            matching = [
                words(text)
                for state, text in texts.get(measure, [])
                if in_state(state, chosen)
            ]
            total += max(matching, default=0)
        most = max(most, total)
    return most, missing


def word_problems(
    counts: dict[str, tuple[int, list[str]]], limits: dict[str, int] = LIMITS
) -> list[str]:
    problems = []
    for page, (count, missing) in counts.items():
        limit = limits.get(page)
        if limit is None:
            problems.append(f"{page}: no word limit in LIMITS")
        elif count > limit:
            problems.append(f"{page}: {count} words, over its limit of {limit}")
        problems += [f"{page}: no export holds {measure}" for measure in missing]
    return problems


def page_counts() -> dict[str, tuple[int, list[str]]]:
    texts = exported_texts()
    return {
        page["displayName"]: word_count(page_slots(folder, page), texts)
        for folder, page in visible_pages()
    }


def bound_measures(node) -> set[str]:
    if isinstance(node, dict):
        found = {node["Measure"]["Property"]} if "Measure" in node else set()
        return found.union(*(bound_measures(value) for value in node.values()))
    if isinstance(node, list):
        return set().union(*(bound_measures(item) for item in node))
    return set()


def header_strings(visual: dict) -> list[str]:
    """Texts the scan reads but the word count leaves out, as it leaves out table cells and axis
    labels: each projection's display name (a table's column headers) and every literal axis
    or legend title."""
    found = [
        projection["displayName"]
        for role in visual["visual"].get("query", {}).get("queryState", {}).values()
        for projection in role.get("projections", [])
        if projection.get("displayName")
    ]
    for entries in visual["visual"].get("objects", {}).values():
        for entry in entries:
            value = literal(entry.get("properties", {}).get("titleText"))
            if value:
                found.append(unquoted(value))
    return found


def visual_strings(
    page: str, visual: dict, texts: dict[str, list[tuple[dict, object]]]
) -> list[str]:
    found = [value for kind, value in slots(page, visual) if kind == "literal"]
    found += header_strings(visual)
    found += [alt for alt in [alt_literal(visual)] if alt]
    for measure in sorted(bound_measures(visual["visual"])):
        found += [text for _, text in texts.get(measure, [])]
    found += [value for row in registered_rows(page, visual) for value in row.values()]
    return [
        text
        for text in dict.fromkeys(found)
        if isinstance(text, str) and not text.startswith(IMAGE_DATA)
    ]


def page_strings(folder, page: dict) -> list[str]:
    texts = exported_texts()
    found = [
        text
        for visual in page_visuals(folder)
        for text in visual_strings(page["name"], visual, texts)
    ]
    return list(dict.fromkeys(found))


def scan_problems(strings: dict[str, list[str]]) -> list[str]:
    return [
        f"{page}: {rule} {match.group()!r} in {text!r}"
        for page, texts in strings.items()
        for text in texts
        for rule, pattern in RULES.items()
        for match in pattern.finditer(text.replace(TITLE, ""))
    ]


def every_page_strings() -> dict[str, list[str]]:
    return {page["displayName"]: page_strings(folder, page) for folder, page in pages()}


def source_line_problems(shown: dict[str, list[tuple[dict, list[str]]]]) -> list[str]:
    return [
        f"{page} does not show {SOURCE_LINE!r} in state {chosen}"
        for page, states in shown.items()
        for chosen, texts in states
        if not any(SOURCE_LINE in str(text) for text in texts)
    ]


def shown_states(
    items: list[tuple[str, str]], texts: dict[str, list[tuple[dict, object]]]
) -> list[tuple[dict, list[str]]]:
    """The texts a page shows in each combination of its export states."""
    measures = [value for kind, value in items if kind == "measure"]
    fixed = [value for kind, value in items if kind == "literal"]
    fixed += [
        text for kind, value in items if kind == "labels" for _, text in texts[value]
    ]
    return [
        (
            chosen,
            fixed
            + [
                text
                for measure in measures
                for state, text in texts.get(measure, [])
                if in_state(state, chosen)
            ],
        )
        for chosen in page_states(measures, texts)
    ]


def shown_texts() -> dict[str, list[tuple[dict, list[str]]]]:
    texts = exported_texts()
    return {
        page["displayName"]: shown_states(page_slots(folder, page), texts)
        for folder, page in visible_pages()
    }


def page_named(name: str):
    return next(
        (folder, page) for folder, page in pages() if page["displayName"] == name
    )


def visual_named(where: tuple[str, str]) -> dict:
    folder, _ = page_named(where[0])
    return copy.deepcopy(next(v for v in page_visuals(folder) if v["name"] == where[1]))


def test_every_page_holds_at_most_its_word_limit():
    counts = page_counts()
    problems = word_problems(counts)
    assert not problems, (
        f"words per page, each at most its limit in {LIMITS}: "
        f"{ {page: count for page, (count, _) in counts.items()} }\n"
        + "\n".join(problems)
    )


def test_word_rule_fails_a_page_over_its_limit():
    counts = page_counts()
    assert word_problems(counts) == []
    texts = exported_texts()
    folder, page = visible_pages()[0]
    limit = LIMITS[page["displayName"]]
    items = [*page_slots(folder, page), ("literal", "planet " * limit)]
    count, missing = word_count(items, texts)
    over = {**counts, page["displayName"]: (count, missing)}
    assert word_problems(over) == [
        f"{page['displayName']}: {count} words, over its limit of {limit}"
    ]


def test_every_visible_page_has_its_own_word_limit():
    assert sorted(LIMITS) == sorted(page["displayName"] for _, page in visible_pages())


def test_word_rule_fails_a_page_without_a_word_limit():
    counts = page_counts()
    _, page = visible_pages()[0]
    limits = {name: n for name, n in LIMITS.items() if name != page["displayName"]}
    assert word_problems(counts, limits) == [
        f"{page['displayName']}: no word limit in LIMITS"
    ]


def test_every_button_slicer_has_its_labels_exported():
    problems = [
        problem
        for folder, page in visible_pages()
        for problem in unexported_slicer_problems(page["name"], page_visuals(folder))
    ]
    assert not problems, "\n".join(problems)


def test_a_button_slicer_counts_the_words_on_its_buttons(monkeypatch):
    folder, _ = page_named("The Census")
    slicer = copy.deepcopy(
        next(
            visual
            for visual in page_visuals(folder)
            if visual["visual"]["visualType"] == BUTTON_SLICER
        )
    )
    rows = [{"Arrangement": "Star type"}, {"Arrangement": "Distance"}]
    monkeypatch.setattr(
        sys.modules[__name__], "registered_rows", lambda page, visual: rows
    )
    items = slots("planted", slicer)
    assert items == [("literal", "Star type"), ("literal", "Distance")]
    assert word_count(items, {}) == (3, [])
    assert unexported_slicer_problems("planted", [slicer]) == []
    monkeypatch.setattr(
        sys.modules[__name__], "registered_rows", lambda page, visual: []
    )
    assert unexported_slicer_problems("planted", [slicer]) == [
        (
            f"planted/{slicer['name']}: no registered export lists the labels of "
            "['Arrangement']"
        )
    ]


def lit(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def bound(measure: str) -> dict:
    return {
        "expr": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": "_Measures"}},
                "Property": measure,
            }
        }
    }


def planted_box(name: str, at: tuple, *paragraphs: list[str]) -> dict:
    x, y, width, height = at
    return {
        "name": name,
        "position": {"x": x, "y": y, "width": width, "height": height},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {"textRuns": [{"value": run} for run in runs]}
                                for runs in paragraphs
                            ]
                        }
                    }
                ]
            },
        },
    }


def planted_card(labels: list[str], names: bool = True) -> dict:
    projections = [
        {
            "field": bound(f"Planets {label}")["expr"],
            "queryRef": f"_Measures.Planets {label}",
            **({"displayName": label} if names else {}),
        }
        for label in labels
    ]
    return {
        "name": "planted-card",
        "visual": {
            "visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": projections}}},
            "objects": {
                "value": [{"properties": {"show": lit("true")}}],
                "label": [
                    {"properties": {"show": lit("true")}, "selector": {"id": "default"}}
                ],
            },
        },
    }


def planted_chart() -> dict:
    return {
        "name": "planted-chart",
        "visual": {
            "visualType": "lineChart",
            "objects": {
                "labels": [
                    {"properties": {"show": lit("true")}},
                    {
                        "properties": {
                            "showDynamicLabels": lit("true"),
                            "dynamicLabelValue": bound("Planted Label"),
                        },
                        "selector": {"metadata": "_Measures.Planted"},
                    },
                ],
                "legend": [{"properties": {"show": lit("true")}}],
            },
        },
    }


def test_word_count_reads_custom_data_label_text():
    chart = planted_chart()
    assert label_slots(chart) == [("labels", "Planted Label")]
    texts = {"Planted Label": [({}, "too hot here"), ({}, "too cold there")]}
    assert word_count([("labels", "Planted Label")], texts) == (6, [])
    off = copy.deepcopy(chart)
    off["visual"]["objects"]["labels"][0]["properties"]["show"] = lit("false")
    assert label_slots(off) == []
    custom = chart["visual"]["objects"]["labels"][1]["properties"]
    custom["dynamicLabelValue"] = lit("'planted label text'")
    assert label_slots(chart) == [("literal", "planted label text")]
    del custom["showDynamicLabels"]
    assert label_slots(chart) == []


def card_labels(card: dict) -> list[str]:
    return [value for kind, value in card_slots(card) if kind == "literal"]


def test_a_card_label_hidden_by_its_own_selector_hides_only_its_own():
    card = planted_card(CARD_LABELS)
    assert card_labels(card) == CARD_LABELS
    card["visual"]["objects"]["label"].append(
        {
            "properties": {"show": lit("false")},
            "selector": {"metadata": "_Measures.Planets both"},
        }
    )
    assert card_labels(card) == CARD_LABELS[:3]


def test_a_card_with_no_label_object_counts_the_labels_power_bi_draws():
    card = planted_card(CARD_LABELS)
    del card["visual"]["objects"]["label"]
    assert card_labels(card) == CARD_LABELS
    lead = planted_card(["Lead"], names=False)
    lead["visual"]["objects"]["label"][0]["properties"]["show"] = lit("false")
    assert card_labels(lead) == []
    del lead["visual"]["objects"]["label"]
    assert card_labels(lead) == ["Planets Lead"]


def test_text_in_two_distinct_visuals_counts_twice_and_once_across_overlay_layers():
    first = planted_box("first", (96, 300, 400, 40), ["found"])
    layer = planted_box("layer", (96, 300, 400, 40), ["found"])
    assert (
        grouped_slots("p", [first, layer], {"layer"}).count(("literal", "found")) == 1
    )
    twin = planted_box("twin", (96, 400, 400, 40), ["found"])
    planted = grouped_slots("p", [first, layer, twin], {"layer"})
    assert planted.count(("literal", "found")) == 2
    assert grouped_slots("p", [first, layer], set()).count(("literal", "found")) == 2


def test_no_page_holds_first_person_meta_text_or_a_statistics_term():
    problems = scan_problems(every_page_strings())
    assert not problems, "\n".join(problems)


def test_scan_fails_a_planted_we_and_a_statistics_term():
    strings = copy.deepcopy(every_page_strings())
    assert scan_problems(strings) == []
    strings["The Census"].append("We ranked 21 planets.")
    strings["Planet card"].append("Its one-sigma range is wide.")
    assert scan_problems(strings) == [
        "The Census: first person 'We' in 'We ranked 21 planets.'",
        "Planet card: statistics term 'one-sigma' in 'Its one-sigma range is wide.'",
    ]


def test_scan_reads_column_headers_and_axis_and_legend_titles():
    texts = exported_texts()
    table = planted_card(["Planet", "Similarity"])
    table["visual"]["visualType"] = "tableEx"
    chart = planted_chart()

    def found() -> list[str]:
        return scan_problems(
            {
                REPORT_PAGES[1]: visual_strings("p", table, texts),
                REPORT_PAGES[2]: visual_strings("p", chart, texts),
            }
        )

    assert found() == []
    projections = table["visual"]["query"]["queryState"]["Data"]["projections"]
    projections[-1]["displayName"] = "Our pick"
    objects = chart["visual"]["objects"]
    objects["valueAxis"] = [{"properties": {"titleText": lit("'Chance, 100%'")}}]
    objects["legend"][0]["properties"]["titleText"] = lit("'Ranked by us'")
    assert sorted(found()) == [
        f"{REPORT_PAGES[1]}: first person 'Our' in 'Our pick'",
        f"{REPORT_PAGES[2]}: first person 'us' in 'Ranked by us'",
        f"{REPORT_PAGES[2]}: statistics term '100%' in 'Chance, 100%'",
    ]


def test_scan_joins_a_paragraph_split_across_runs():
    texts = exported_texts()
    box = visual_named(FOOTER_FORMULA)
    page = page_named(FOOTER_FORMULA[0])[1]["name"]
    assert scan_problems({FOOTER_FORMULA[0]: visual_strings(page, box, texts)}) == []
    [paragraph, *_] = box["visual"]["objects"]["general"][0]["properties"]["paragraphs"]
    paragraph["textRuns"] = [{"value": "The pick is o"}, {"value": "urs to make."}]
    assert scan_problems({FOOTER_FORMULA[0]: visual_strings(page, box, texts)}) == [
        f"{FOOTER_FORMULA[0]}: first person 'ours' in 'The pick is ours to make.'"
    ]


def test_scan_matches_100_percent_with_decimals_or_a_space_and_ourselves():
    strings = {
        "The method": [
            "Chance 100.0% inside.",
            "Chance 100\u00a0% inside.",
            "Chance 2100% and 12.5% inside.",
            "Checked by ourselves.",
        ]
    }
    assert scan_problems(strings) == [
        "The method: statistics term '100.0%' in 'Chance 100.0% inside.'",
        "The method: statistics term '100\\xa0%' in 'Chance 100\\xa0% inside.'",
        "The method: first person 'ourselves' in 'Checked by ourselves.'",
    ]


def test_every_visible_page_shows_the_source_line():
    problems = source_line_problems(shown_texts())
    assert not problems, "\n".join(problems)


def test_source_line_rule_fails_a_page_without_it():
    texts = shown_texts()
    assert source_line_problems(texts) == []
    page = REPORT_PAGES[2]
    texts[page] = [
        (chosen, [text for text in shown if SOURCE_LINE not in str(text)])
        for chosen, shown in texts[page]
    ]
    assert texts[page]
    assert source_line_problems(texts) == [
        f"{page} does not show {SOURCE_LINE!r} in state {chosen}"
        for chosen, _ in texts[page]
    ]


def test_source_line_rule_fails_one_state_without_it():
    items = [("measure", "Source Line")]
    texts = {
        "Source Line": [
            ({"Arrangement": "Star type"}, SOURCE_LINE),
            ({"Arrangement": "Distance"}, SOURCE_LINE),
        ]
    }
    assert source_line_problems({"p": shown_states(items, texts)}) == []
    texts["Source Line"][1] = ({"Arrangement": "Distance"}, "")
    assert source_line_problems({"p": shown_states(items, texts)}) == [
        f"p does not show {SOURCE_LINE!r} in state {{'Arrangement': 'Distance'}}"
    ]
