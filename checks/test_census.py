"""The Census's own checks: every layer's recounted points fit under its point limit, the
Planet card opens from the hit layer only, and no text is set under 12 pt."""

import copy
import json
import re

import pytest
import recount_census
from test_layers import SCATTER, point_count_problems
from test_report_lint import (
    CHECKS,
    MIN_FONT_SIZE,
    REPORT,
    label,
    literal,
    load,
    page_set,
    placed_visuals,
    tooltip_problems,
)
from write_results import DAX_RESULTS, MODEL_DEFINITION

PAGE = "e2a0c3n5u5s0000p0001"
HIT_LAYER = f"{PAGE}/c3n5u5s00000000v0009"
GHOST_LAYER = f"{PAGE}/c3n5u5s00000000v0001"
ORBITS_LAYER = f"{PAGE}/c3n5u5s00000000v0004"
PLANET_CARD = "Planet card"


def census_layers(placed: dict[str, dict]) -> list[tuple[str, dict]]:
    return [
        (where.split("/")[0], visual)
        for where, visual in placed.items()
        if where.startswith(f"{PAGE}/") and visual["visual"]["visualType"] == SCATTER
    ]


def recounted() -> tuple[list[dict], dict[str, list[dict]]]:
    """The Census's registry entries, each with its recount's rows standing in for its export."""
    entries = load(CHECKS / "numbers" / "census.json")["entries"]
    rows = {
        entry["id"]: getattr(recount_census, entry["recount"])() for entry in entries
    }
    return entries, rows


def opened_tooltips(placed: dict[str, dict]) -> list[str]:
    """Every Census scatter but the hit layer turns its tooltip off: the hit layer on top of the
    stack takes every hover, so a layer under it opens nothing."""
    problems = []
    for page, visual in census_layers(placed):
        if f"{page}/{visual['name']}" == HIT_LAYER:
            continue
        settings = (
            visual["visual"].get("visualContainerObjects", {}).get("visualTooltip", [])
        )
        shown = [literal(entry.get("properties", {}).get("show")) for entry in settings]
        if not shown or any(value != "false" for value in shown):
            problems.append(f"{label(page, visual)} does not turn its tooltip off")
    return problems


def planet_card_problems(placed: dict[str, dict]) -> list[str]:
    _, found = page_set()
    return tooltip_problems(placed, found, {HIT_LAYER: PLANET_CARD}) + opened_tooltips(
        placed
    )


@pytest.mark.starter
def test_every_census_layer_draws_its_recounted_points_under_its_limit():
    entries, rows = recounted()
    problems = point_count_problems(census_layers(placed_visuals()), entries, rows)
    assert not problems, "\n".join(problems)


@pytest.mark.starter
def test_layer_count_rule_fails_a_ghost_layer_under_its_recounted_points():
    placed = copy.deepcopy(placed_visuals())
    general = placed[GHOST_LAYER]["visual"]["objects"]["general"][0]["properties"]
    general["dataVolume"] = {"expr": {"Literal": {"Value": "3500L"}}}
    entries, rows = recounted()
    ghost = placed[GHOST_LAYER]
    assert point_count_problems(census_layers(placed), entries, rows) == [
        f"{label(PAGE, ghost)}: 5790 points over its limit of 3500"
    ]


def test_only_the_21s_layer_opens_the_planet_card():
    problems = planet_card_problems(placed_visuals())
    assert not problems, "\n".join(problems)


def test_planet_card_rule_fails_a_context_layer_tooltip_and_a_silent_hit_layer():
    placed = copy.deepcopy(placed_visuals())
    orbits = placed[ORBITS_LAYER]["visual"]["visualContainerObjects"]
    orbits["visualTooltip"][0]["properties"]["show"] = {
        "expr": {"Literal": {"Value": "true"}}
    }
    hit = placed[HIT_LAYER]["visual"]["visualContainerObjects"]
    hit["visualTooltip"][0]["properties"]["show"] = {
        "expr": {"Literal": {"Value": "false"}}
    }
    problems = planet_card_problems(placed)
    assert any(problem.startswith(HIT_LAYER) for problem in problems), problems
    assert (
        f"{label(PAGE, placed[ORBITS_LAYER])} does not turn its tooltip off" in problems
    )


POINT_SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:pt|D|L)?")


def font_sizes(node, where: str = "") -> list[tuple[str, float]]:
    """Every font size a visual.json sets, as a textbox run's textStyle ("12pt") or as a
    formatting literal ("15D") on a card's values or labels, an axis, a title or a slicer."""
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            path = f"{where}/{key}"
            if key.lower().endswith("fontsize"):
                text = literal(value) if isinstance(value, dict) else value
                matched = POINT_SIZE.fullmatch(str(text).strip("'")) if text else None
                if matched:
                    found.append((path, float(matched.group(1))))
                continue
            found += font_sizes(value, path)
    elif isinstance(node, list):
        for number, value in enumerate(node):
            found += font_sizes(value, f"{where}/{number}")
    return found


def census_visuals() -> list[dict]:
    folder = REPORT / "definition" / "pages" / PAGE / "visuals"
    return [load(path) for path in sorted(folder.glob("*/visual.json"))]


def small_text_problems(visuals: list[dict]) -> list[str]:
    return [
        f"{label(PAGE, visual)} {where}: {size:g} pt, under {MIN_FONT_SIZE}"
        for visual in visuals
        for where, size in font_sizes(visual["visual"])
        if size < MIN_FONT_SIZE
    ]


def test_no_census_text_is_set_under_12_pt():
    problems = small_text_problems(census_visuals())
    assert not problems, "\n".join(problems)


def test_small_text_rule_fails_a_10_pt_label_and_an_11_pt_card_value():
    visuals = copy.deepcopy(census_visuals())
    star = next(v for v in visuals if v["name"].endswith("v0025"))
    run = star["visual"]["objects"]["general"][0]["properties"]["paragraphs"][0]
    run["textRuns"][0]["textStyle"]["fontSize"] = "10pt"
    panel = next(v for v in visuals if v["name"].endswith("v0042"))
    value = panel["visual"]["objects"]["value"][0]["properties"]
    value["fontSize"] = {"expr": {"Literal": {"Value": "11D"}}}
    run_size = (
        "/objects/general/0/properties/paragraphs/0/textRuns/0/textStyle/fontSize"
    )
    value_size = "/objects/value/0/properties/fontSize"
    assert small_text_problems(visuals) == [
        f"{label(PAGE, star)} {run_size}: 10 pt, under {MIN_FONT_SIZE}",
        f"{label(PAGE, panel)} {value_size}: 11 pt, under {MIN_FONT_SIZE}",
    ]


DISCOVERIES_VISUAL = "c3n5u5s00000000v0060"
BIAS_NOTE_VISUAL = "c3n5u5s00000000v0061"
METHODS_VISUAL = "c3n5u5s00000000v0033"
ZONES_VISUAL = "c3n5u5s00000000v0034"


def field_ref(projection: dict) -> tuple[str, str] | None:
    field = projection.get("field", {})
    for kind in ("Column", "Measure"):
        if kind in field:
            entity = field[kind]["Expression"]["SourceRef"]["Entity"]
            return entity, field[kind]["Property"]
    return None


def discoveries_problems(visuals: list[dict], page: dict) -> list[str]:
    """The discoveries-per-year column chart plots DimYear[Year] by _Census[Method Found],
    formats its y-axis without K suffixes, draws opaque Kepler 2009 and TESS 2018 reference lines,
    and receives DataFilter from methods and zones."""
    problems = []
    by_name = {visual["name"]: visual for visual in visuals}
    chart = by_name.get(DISCOVERIES_VISUAL)
    if chart is None:
        return [f"{PAGE}/{DISCOVERIES_VISUAL} is missing"]
    if chart["visual"]["visualType"] != "clusteredColumnChart":
        problems.append(
            f"{DISCOVERIES_VISUAL} is {chart['visual']['visualType']}, not clusteredColumnChart"
        )
    query = chart["visual"].get("query", {}).get("queryState", {})
    category = [
        field_ref(p) for p in query.get("Category", {}).get("projections", [])
    ]
    values = [field_ref(p) for p in query.get("Y", {}).get("projections", [])]
    if category != [("DimYear", "Year")] or values != [("_Census", "Method Found")]:
        problems.append(
            f"{DISCOVERIES_VISUAL} binds Category={category} Y={values}, "
            "expected [('DimYear', 'Year')] and [('_Census', 'Method Found')]"
        )
    value_axis = chart["visual"].get("objects", {}).get("valueAxis", [{}])[0].get(
        "properties", {}
    )
    if literal(value_axis.get("labelDisplayUnits")) != "1D":
        problems.append(
            f"{DISCOVERIES_VISUAL} valueAxis labelDisplayUnits is "
            f"{literal(value_axis.get('labelDisplayUnits'))}, expected 1D"
        )
    lines = chart["visual"].get("objects", {}).get("xAxisReferenceLine", [])
    seen = {}
    for line in lines:
        props = line.get("properties", {})
        name = literal(props.get("displayName"))
        val = literal(props.get("value"))
        transp = literal(props.get("transparency"))
        shown = literal(props.get("show"))
        seen[name] = (val, transp, shown)
    for display_name, year in (("Kepler 2009", "2009"), ("TESS 2018", "2018")):
        key = f"'{display_name}'"
        expected = (f"{year}D", "0D", "true")
        if seen.get(key) != expected:
            problems.append(
                f"{DISCOVERIES_VISUAL} reference line {display_name}: got {seen.get(key)}, "
                f"expected {expected}"
            )
    interactions = {
        (item["source"], item["target"]): item["type"]
        for item in page.get("visualInteractions", [])
    }
    for source in (METHODS_VISUAL, ZONES_VISUAL):
        if interactions.get((source, DISCOVERIES_VISUAL)) != "DataFilter":
            problems.append(
                f"{source} -> {DISCOVERIES_VISUAL} interaction is "
                f"{interactions.get((source, DISCOVERIES_VISUAL))}, expected DataFilter"
            )
    return problems


def zones_rate_problems(visuals: list[dict]) -> list[str]:
    """The habitable-zone chart is a clusteredBarChart plotting Slice In Zone Rate with
    dynamic Slice Label data labels."""
    by_name = {visual["name"]: visual for visual in visuals}
    chart = by_name.get(ZONES_VISUAL)
    if chart is None:
        return [f"{PAGE}/{ZONES_VISUAL} is missing"]
    problems = []
    if chart["visual"]["visualType"] != "clusteredBarChart":
        problems.append(
            f"{ZONES_VISUAL} is {chart['visual']['visualType']}, not clusteredBarChart"
        )
    query = chart["visual"].get("query", {}).get("queryState", {})
    category = [
        field_ref(p) for p in query.get("Category", {}).get("projections", [])
    ]
    values = [field_ref(p) for p in query.get("Y", {}).get("projections", [])]
    if category != [("Slice", "SliceName")] or values != [
        ("_Census", "Slice In Zone Rate")
    ]:
        problems.append(
            f"{ZONES_VISUAL} binds Category={category} Y={values}, "
            "expected [('Slice', 'SliceName')] and [('_Census', 'Slice In Zone Rate')]"
        )
    labels = chart["visual"].get("objects", {}).get("labels", [])
    dynamic = [
        entry.get("properties", {}).get("dynamicLabelValue", {}).get("expr", {})
        for entry in labels
        if "dynamicLabelValue" in entry.get("properties", {})
    ]
    bound = [
        (
            expr["Measure"]["Expression"]["SourceRef"]["Entity"],
            expr["Measure"]["Property"],
        )
        for expr in dynamic
        if "Measure" in expr
    ]
    if bound != [("_Census", "Slice Label")]:
        problems.append(
            f"{ZONES_VISUAL} dynamic labels bind {bound}, expected [('_Census', 'Slice Label')]"
        )
    return problems


def bias_note_problems(visuals: list[dict]) -> list[str]:
    """The transit-bias note binds _Census[Transit Bias Note] and its alt text."""
    by_name = {visual["name"]: visual for visual in visuals}
    note = by_name.get(BIAS_NOTE_VISUAL)
    if note is None:
        return [f"{PAGE}/{BIAS_NOTE_VISUAL} is missing"]
    problems = []
    runs = [
        run.get("value")
        for general in note["visual"].get("objects", {}).get("general", [])
        for paragraph in general.get("properties", {}).get("paragraphs", [])
        for run in paragraph.get("textRuns", [])
    ]
    bound = [
        (
            run["expr"]["Measure"]["Expression"]["SourceRef"]["Entity"],
            run["expr"]["Measure"]["Property"],
        )
        for run in runs
        if isinstance(run, dict) and "Measure" in run.get("expr", {})
    ]
    if bound != [("_Census", "Transit Bias Note")]:
        problems.append(
            f"{BIAS_NOTE_VISUAL} binds {bound}, expected [('_Census', 'Transit Bias Note')]"
        )
    alt = [
        general.get("properties", {}).get("altText", {}).get("expr", {})
        for general in note["visual"].get("visualContainerObjects", {}).get("general", [])
    ]
    alt_bound = [
        (
            expr["Measure"]["Expression"]["SourceRef"]["Entity"],
            expr["Measure"]["Property"],
        )
        for expr in alt
        if "Measure" in expr
    ]
    if alt_bound != [("_Census", "Alt Transit Bias Note")]:
        problems.append(
            f"{BIAS_NOTE_VISUAL} altText binds {alt_bound}, "
            "expected [('_Census', 'Alt Transit Bias Note')]"
        )
    return problems


def test_census_discoveries_chart_and_interactions():
    page = load(REPORT / "definition" / "pages" / PAGE / "page.json")
    problems = discoveries_problems(census_visuals(), page)
    assert not problems, "\n".join(problems)


def test_discoveries_rule_fails_missing_line_and_wrong_interaction():
    visuals = copy.deepcopy(census_visuals())
    page = copy.deepcopy(load(REPORT / "definition" / "pages" / PAGE / "page.json"))
    chart = next(v for v in visuals if v["name"] == DISCOVERIES_VISUAL)
    chart["visual"]["objects"]["xAxisReferenceLine"][1]["properties"]["transparency"] = {
        "expr": {"Literal": {"Value": "50D"}}
    }
    for item in page["visualInteractions"]:
        if item["source"] == METHODS_VISUAL and item["target"] == DISCOVERIES_VISUAL:
            item["type"] = "HighlightFilter"
    problems = discoveries_problems(visuals, page)
    assert any("reference line TESS 2018" in p for p in problems), problems
    assert any("HighlightFilter" in p for p in problems), problems


def zones_rate_axis_problems(rows: list[dict], tmdl: str) -> list[str]:
    """Under every cross-filter (method or year), Slice Rate Axis End stays positive and at least
    1.9 times every slice's in-zone rate so no bar overflows or pushes its label onto green."""
    problems = []
    block = tmdl.split("measure 'Slice Rate Axis End' =")[1].split("formatString:")[0]
    if "filteredMax" not in block or "CALCULATE ( COUNTROWS ( FactPlanet ), FactPlanet[ZoneSide]" not in block:
        problems.append(
            "Slice Rate Axis End must compute a filtered maximum without REMOVEFILTERS(FactPlanet)"
        )
    for row in rows:
        rate = row["rate"]
        axis_end = row["axis_end"]
        if axis_end <= 0:
            problems.append(f"{row['filter']} {row['SliceName']}: axis_end {axis_end} <= 0")
        elif rate > 0 and axis_end + 1e-9 < recount_census.SLICE_AXIS_SPAN * rate:
            problems.append(
                f"{row['filter']} {row['SliceName']}: rate {rate:.4f} clips axis_end {axis_end:.4f}"
            )
    return problems


def test_zones_rate_axis_end_follows_cross_filters_and_never_clips():
    rows = json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"][
        "census-zones-filtered-axis"
    ]
    tmdl = (MODEL_DEFINITION / "tables" / "_Census.tmdl").read_text(encoding="utf-8-sig")
    problems = zones_rate_axis_problems(rows, tmdl)
    assert not problems, "\n".join(problems)


def test_zones_rate_axis_rule_fails_unfiltered_axis_end():
    unfiltered_end = 1.9 * (45 / 560)
    old_rows = [
        {
            "filter": "Radial velocity",
            "SliceName": "Red dwarfs",
            "rate": 28 / 167,
            "axis_end": unfiltered_end,
        },
        {
            "filter": "Year 1998",
            "SliceName": "Red dwarfs",
            "rate": 1.0,
            "axis_end": unfiltered_end,
        },
    ]
    old_tmdl = (
        "\tmeasure 'Slice Rate Axis End' =\n"
        "\t\t\t1.9 * MAXX ( ALL ( Slice ), DIVIDE ( CALCULATE ( COUNTROWS ( FactPlanet ), REMOVEFILTERS ( FactPlanet ) ), 1 ) )\n"
        "\t\tformatString: 0.0%\n"
    )
    problems = zones_rate_axis_problems(old_rows, old_tmdl)
    assert any("REMOVEFILTERS(FactPlanet)" in p for p in problems), problems
    assert any("Radial velocity Red dwarfs" in p for p in problems), problems
    assert any("Year 1998 Red dwarfs" in p for p in problems), problems


def test_census_zones_rate_bars_and_bias_note():
    visuals = census_visuals()
    problems = zones_rate_problems(visuals) + bias_note_problems(visuals)
    assert not problems, "\n".join(problems)


def test_zones_rate_and_bias_note_rules_fail_planted_wrong_bindings():
    visuals = copy.deepcopy(census_visuals())
    zones = next(v for v in visuals if v["name"] == ZONES_VISUAL)
    zones["visual"]["visualType"] = "barChart"
    note = next(v for v in visuals if v["name"] == BIAS_NOTE_VISUAL)
    run = note["visual"]["objects"]["general"][0]["properties"]["paragraphs"][0]["textRuns"][0]
    run["value"] = "Hardcoded bias note"
    problems = zones_rate_problems(visuals) + bias_note_problems(visuals)
    assert any("barChart, not clusteredBarChart" in p for p in problems), problems
    assert any("Transit Bias Note" in p for p in problems), problems
