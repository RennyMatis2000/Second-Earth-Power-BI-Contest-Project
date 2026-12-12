import copy
import json
import re

from recount import RECOUNT_RESULTS, TIER_SYMBOL, card_colour
from recount_shortlist import TIER_COLOUR, VERDICT_TEXT_COLOUR
from test_report_lint import (
    PAGES,
    ROOT,
    box,
    literal,
    load,
    page_set,
    page_visuals,
    placed_visuals,
    tooltip_problems,
)
from write_results import DAX_RESULTS, MODEL_DEFINITION

TIER_COUNTS = [
    ("Observe now", 5),
    ("Re-measure first", 6),
    ("Measure size first", 7),
    ("Hold", 3),
]
EVERY_PLANET_COLUMNS = {
    "StarTypeBand",
    "DistanceBand",
    "IsPlaced",
    "FirstFail",
    "FirstFailOrder",
    "MethodGroup",
    "MethodGroupOrder",
    "ZoneSide",
    "ZoneSideOrder",
    "CensusRadius",
    "CensusAngleStar",
    "CensusAngleDist",
    "CensusXStar",
    "CensusYStar",
    "CensusXDist",
    "CensusYDist",
}
ESTIMATED_RADII = 9
CALCULATED_COLUMN = re.compile(
    r"^\tcolumn\s+('(?:[^']|'')*'|[^\s=]+)\s*=", re.MULTILINE
)


def exported(query_id: str) -> list[dict]:
    return json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"][query_id]


def added_fact_planet_columns() -> set[str]:
    text = (MODEL_DEFINITION / "tables" / "FactPlanet.tmdl").read_text(
        encoding="utf-8-sig"
    )
    return {name.strip("'") for name in CALCULATED_COLUMN.findall(text)}


def test_tier_counts_are_5_6_7_3_in_tier_order():
    rows = exported("tier-counts")
    assert [(row["ActionTier"], row["planets"]) for row in rows] == TIER_COUNTS


def test_every_chance_lies_between_0_and_1():
    outside = [
        f"{row['PlanetName']} {column} {row[column]}"
        for row in exported("candidate-columns")
        for column in ("ChanceInZone", "ChanceRocky")
        if row[column] is not None and not 0 <= row[column] <= 1
    ]
    assert not outside, "chances outside [0, 1]:\n" + "\n".join(outside)


def test_only_kepler_62_f_lacks_a_zone_chance_and_only_estimated_radii_lack_a_rocky_chance():
    rows = exported("candidate-columns")
    no_zone = {row["PlanetName"] for row in rows if row["ChanceInZone"] is None}
    no_rocky = {row["PlanetName"] for row in rows if row["ChanceRocky"] is None}
    estimated = {
        row["PlanetName"] for row in rows if row["RadiusSource"] == "Estimated"
    }
    assert no_zone == {"Kepler-62 f"}
    assert len(estimated) == ESTIMATED_RADII
    assert no_rocky == estimated


def test_no_added_column_is_set_outside_the_21():
    counts = exported("columns-outside-baseline")[0]
    added = added_fact_planet_columns()
    assert EVERY_PLANET_COLUMNS <= added, (
        f"columns listed as set for every planet are not on FactPlanet: {sorted(EVERY_PLANET_COLUMNS - added)}"
    )
    assert set(counts) == added - EVERY_PLANET_COLUMNS, (
        "checks/dax/columns-outside-baseline.dax must count every calculated column on FactPlanet"
        " that is not listed in EVERY_PLANET_COLUMNS"
    )
    set_outside = {column: count for column, count in counts.items() if count != 0}
    assert not set_outside, (
        f"columns with values outside the 21 candidates: {set_outside}"
    )


SHORTLIST = "e2a0s4o7r3t0000p0002"
THREE_TESTS = "The method"
PLANET_CARD = "Planet card"
DRILL_FIELD = ("FactPlanet", "PlanetName")
FLAG_FIELD = ("SeatFlag", "Flag")
BUTTON_TOOLTIP = "'Ctrl+click in Power BI Desktop'"
ROUTE = "'PageNavigation'"
DATA_FILTER, NO_FILTER = "DataFilter", "NoFilter"
RANKED_TABLE = "22a00000000000000007"
TRADEOFF_SCATTER = "22a00000000000000010"
FLAG_BAR = "22a00000000000000030"
PANEL = "22a00000000000000040"
EARTH_BARS = "22a00000000000000041"
THE_ASK = "22a00000000000000045"
SHOWING = "22a00000000000000050"
TABLE_CARD = "22a00000000000000064"
SCATTER_CARD = "22a00000000000000065"
FLAG_CARD = "22a00000000000000062"
DOSSIER_CARD = "22a00000000000000063"
ASK_CARD = "22a00000000000000071"
SHOWN = (PANEL, EARTH_BARS, SHOWING)
TOOLTIP_LAYERS = {
    f"{SHORTLIST}/{RANKED_TABLE}": PLANET_CARD,
    f"{SHORTLIST}/{TRADEOFF_SCATTER}": PLANET_CARD,
}
EXPECTED_TABLE_COLUMNS = [
    ("SeatPoint.ShortlistRank", "#"),
    ("SeatPoint.FlaggedName", "Planet"),
    ("_Shortlist.Seat Verdict", "Tier"),
    ("_Shortlist.Seat Similarity", "Similarity"),
    ("_Shortlist.Seat Size Range", "Size range"),
    ("_Shortlist.Seat Zone Pos", "Zone pos."),
    ("_Shortlist.Seat Zone Chance", "Zone chance"),
    ("_Shortlist.Seat Light Years", "Light years"),
    ("_Shortlist.Seat Star", "Star"),
]
MAX_TABLE_WIDTH_SUM = 960
MAX_ROW_PADDING = 2
CARD_PADDING = 16
PANEL_LINE_LIMIT = 42
PANEL_LINE_FIELDS = ("rank", "star", "distance", "zone", "settle", "note")
EVIDENCE_PREFIX = "Evidence needed: "
OLD_SETTLING_LABELS = ("To settle:", "Next:", "Next measurement:")


def shortlist() -> tuple[dict, list[dict]]:
    folder = PAGES / SHORTLIST
    return load(folder / "page.json"), page_visuals(folder)


def page_ids() -> dict[str, str]:
    _, found = page_set()
    return {page["displayName"]: name for name, page in found.items()}


def field(expression: dict) -> tuple[str, str]:
    column = expression.get("Column", {})
    entity = column.get("Expression", {}).get("SourceRef", {}).get("Entity")
    return entity, column.get("Property")


def measure_name(expression: dict) -> tuple[str | None, str | None]:
    measure = expression.get("Measure", {})
    entity = measure.get("Expression", {}).get("SourceRef", {}).get("Entity")
    return entity, measure.get("Property")


def properties(visual: dict, name: str) -> dict:
    entries = visual["visual"].get("objects", {}).get(name, [{}])
    return entries[0].get("properties", {}) if entries else {}


def container_properties(visual: dict, name: str) -> dict:
    entries = visual["visual"].get("visualContainerObjects", {}).get(name, [{}])
    return entries[0].get("properties", {}) if entries else {}


def overlaps(first: tuple, second: tuple) -> bool:
    x, y, width, height = first
    other_x, other_y, other_width, other_height = second
    return (
        x < other_x + other_width
        and other_x < x + width
        and y < other_y + other_height
        and other_y < y + height
    )


def padded_inside(inner: tuple, card: tuple, padding: int = CARD_PADDING) -> bool:
    x, y, width, height = inner
    cx, cy, cwidth, cheight = card
    return (
        cx + padding <= x
        and cy + padding <= y
        and x + width <= cx + cwidth - padding
        and y + height <= cy + cheight - padding
    )


def drill_problems(page: dict) -> list[str]:
    """A drill on FactPlanet[PlanetName] lands on The Shortlist with Keep all filters off."""
    binding = page.get("pageBinding", {})
    problems = []
    if binding.get("type") != "Drillthrough":
        problems.append("The Shortlist is not a drill-through page")
    if binding.get("acceptsFilterContext") != "None":
        problems.append("The Shortlist keeps all filters on a drill")
    bound = [
        field(entry.get("fieldExpr", {})) for entry in binding.get("parameters", [])
    ]
    if bound != [DRILL_FIELD]:
        problems.append(f"The Shortlist's drill binds {bound}, not {[DRILL_FIELD]}")
    filters = [
        entry
        for entry in page.get("filterConfig", {}).get("filters", [])
        if entry.get("howCreated") == "Drillthrough"
    ]
    drills = [field(entry.get("field", {})) for entry in filters]
    if drills != [DRILL_FIELD]:
        problems.append(f"The Shortlist's drill filters {drills}, not {[DRILL_FIELD]}")
    if any("filter" in entry for entry in filters):
        problems.append("The Shortlist's drill filter keeps a saved value")
    return problems


def link(visual: dict) -> dict:
    entries = visual["visual"].get("visualContainerObjects", {}).get("visualLink", [])
    return {
        name: literal(value)
        for entry in entries
        for name, value in entry.get("properties", {}).items()
    }


def route_problems(visuals: list[dict], ids: dict[str, str]) -> list[str]:
    """Every button on the page routes to The method with the Ctrl+click tooltip."""
    problems = []
    target = f"'{ids[THREE_TESTS]}'"
    buttons = [v for v in visuals if v["visual"]["visualType"] == "actionButton"]
    if not buttons:
        problems.append("The Shortlist has no route to The method")
    for visual in buttons:
        shown = link(visual)
        where = visual["name"]
        if shown.get("show") != "true" or shown.get("type") != ROUTE:
            problems.append(f"{where} is not a page route: {shown}")
        elif shown.get("navigationSection") != target:
            problems.append(
                f"{where} goes to {shown.get('navigationSection')}, not {target}"
            )
        if shown.get("tooltip") != BUTTON_TOOLTIP:
            problems.append(f"{where} has the tooltip {shown.get('tooltip')}")
    return problems


def category(visual: dict) -> list[tuple[str, str]]:
    state = visual["visual"].get("query", {}).get("queryState", {})
    return [
        field(entry["field"])
        for entry in state.get("Category", {}).get("projections", [])
    ]


def flag_problems(visuals: list[dict]) -> list[str]:
    [flag] = [v for v in visuals if v["name"] == FLAG_BAR]
    if category(flag) != [FLAG_FIELD]:
        return [f"the flag bar sits on {category(flag)}, not {[FLAG_FIELD]}"]
    return []


def card_layers(visuals: list[dict], card: str) -> list[str]:
    return sorted(
        visual["name"]
        for visual in visuals
        for entry in visual["visual"]
        .get("visualContainerObjects", {})
        .get("visualTooltip", [])
        if literal(entry.get("properties", {}).get("section")) == f"'{card}'"
        and literal(entry.get("properties", {}).get("show")) == "true"
    )


def ranked_table_problems(visual: dict) -> list[str]:
    """The ranked tableEx shows all 9 columns sorted by ShortlistRank with zero scrollbars,
    conditional tier text colour, no title and Planet card tooltip."""
    problems = []
    if visual["visual"]["visualType"] != "tableEx":
        return [f"{visual['name']} is {visual['visual']['visualType']}, not tableEx"]
    query = visual["visual"].get("query", {})
    projections = query.get("queryState", {}).get("Values", {}).get("projections", [])
    actual_cols = [
        (entry.get("queryRef"), entry.get("displayName")) for entry in projections
    ]
    if actual_cols != EXPECTED_TABLE_COLUMNS:
        problems.append(
            f"table columns are {actual_cols}, not {EXPECTED_TABLE_COLUMNS}"
        )
    sort = query.get("sortDefinition", {}).get("sort", [])
    sort_spec = [
        (field(entry.get("field", {})), entry.get("direction")) for entry in sort
    ]
    if sort_spec != [(("SeatPoint", "ShortlistRank"), "Ascending")]:
        problems.append(f"table sort is {sort_spec}, not SeatPoint[ShortlistRank] Ascending")
    if literal(properties(visual, "total").get("totals")) != "false":
        problems.append("table totals are not off")
    headers = properties(visual, "columnHeaders")
    values = properties(visual, "values")
    if literal(headers.get("wordWrap")) != "false":
        problems.append("columnHeaders wordWrap is not false")
    if literal(values.get("wordWrap")) != "false":
        problems.append("values wordWrap is not false")
    widths = {
        entry.get("selector", {}).get("metadata"): float(
            (literal(entry.get("properties", {}).get("value")) or "0").rstrip("D")
        )
        for entry in visual["visual"].get("objects", {}).get("columnWidth", [])
    }
    missing_widths = [ref for ref, _ in EXPECTED_TABLE_COLUMNS if ref not in widths]
    if missing_widths:
        problems.append(f"missing columnWidth entries for {missing_widths}")
    total_width = sum(widths.get(ref, 0) for ref, _ in EXPECTED_TABLE_COLUMNS)
    if total_width > MAX_TABLE_WIDTH_SUM:
        problems.append(
            f"column widths sum to {total_width:g}, over {MAX_TABLE_WIDTH_SUM}"
        )
    row_pad = float(
        (literal(properties(visual, "grid").get("rowPadding")) or "0").rstrip("D")
    )
    if row_pad > MAX_ROW_PADDING:
        problems.append(f"grid rowPadding is {row_pad:g}, over {MAX_ROW_PADDING}")
    verdict_entries = [
        entry
        for entry in visual["visual"].get("objects", {}).get("values", [])
        if entry.get("selector", {}).get("metadata") == "_Shortlist.Seat Verdict"
    ]
    verdict_measure = [
        measure_name(
            entry.get("properties", {}).get("fontColor", {}).get("solid", {}).get("color", {}).get("expr", {})
        )
        for entry in verdict_entries
    ]
    if verdict_measure != [("_Shortlist", "Seat Verdict Text Colour")]:
        problems.append(
            f"Seat Verdict fontColor binds {verdict_measure}, not [Seat Verdict Text Colour]"
        )
    if literal(container_properties(visual, "title").get("show")) != "false":
        problems.append("table title is not hidden")
    return problems


def tradeoff_scatter_problems(visual: dict) -> list[str]:
    """The trade-off scatter plots SeatPoint[PlanetName] on log distance vs Earth similarity
    with opaque Venus 0.778 line, tier fill colour and Tradeoff Scatter Note subtitle."""
    problems = []
    if visual["visual"]["visualType"] != "scatterChart":
        return [f"{visual['name']} is {visual['visual']['visualType']}, not scatterChart"]
    state = visual["visual"].get("query", {}).get("queryState", {})
    if category(visual) != [("SeatPoint", "PlanetName")]:
        problems.append(f"scatter Category is {category(visual)}, not SeatPoint[PlanetName]")
    if state.get("Series", {}).get("projections"):
        problems.append("scatter must not have a Series field")
    x_fields = [
        measure_name(entry["field"])
        for entry in state.get("X", {}).get("projections", [])
    ]
    y_fields = [
        measure_name(entry["field"])
        for entry in state.get("Y", {}).get("projections", [])
    ]
    if x_fields != [("_Shortlist", "Scatter Distance Ly")]:
        problems.append(f"scatter X is {x_fields}, not _Shortlist[Scatter Distance Ly]")
    if y_fields != [("_Shortlist", "Seat Similarity")]:
        problems.append(f"scatter Y is {y_fields}, not _Shortlist[Seat Similarity]")
    size_fields = [
        measure_name(entry["field"])
        for entry in state.get("Size", {}).get("projections", [])
    ]
    if size_fields != [("_Shortlist", "Scatter Tier Size")]:
        problems.append(
            f"scatter Size is {size_fields}, not _Shortlist[Scatter Tier Size]"
        )
    x_axis = properties(visual, "categoryAxis")
    if literal(x_axis.get("logAxisScale")) != "true":
        problems.append("scatter X axis logAxisScale is not true")
    if (literal(x_axis.get("start")), literal(x_axis.get("end"))) != ("3D", "1500D"):
        problems.append(
            f"scatter X range is {(literal(x_axis.get('start')), literal(x_axis.get('end')))}"
        )
    if literal(x_axis.get("showAxisTitle")) != "true" or literal(
        x_axis.get("titleText")
    ) != "'Distance (light years, log)'":
        problems.append(f"scatter X axis title is {literal(x_axis.get('titleText'))}")
    y_axis = properties(visual, "valueAxis")
    if (literal(y_axis.get("start")), literal(y_axis.get("end"))) != ("0.5D", "1.0D"):
        problems.append(
            f"scatter Y range is {(literal(y_axis.get('start')), literal(y_axis.get('end')))}"
        )
    if literal(y_axis.get("switchAxisPosition")) != "true":
        problems.append("scatter Y axis switchAxisPosition is not true")
    ref = properties(visual, "y1AxisReferenceLine")
    if (
        literal(ref.get("show")) != "true"
        or literal(ref.get("value")) != "0.778D"
        or literal(ref.get("displayName")) != "'Venus 0.778'"
        or literal(ref.get("transparency")) != "0D"
    ):
        problems.append(
            f"Venus reference line invalid: show={literal(ref.get('show'))}, "
            f"value={literal(ref.get('value'))}, name={literal(ref.get('displayName'))}, "
            f"transparency={literal(ref.get('transparency'))}"
        )
    fill_entries = visual["visual"].get("objects", {}).get("dataPoint", [])
    fill_measures = [
        measure_name(
            entry.get("properties", {}).get("fill", {}).get("solid", {}).get("color", {}).get("expr", {})
        )
        for entry in fill_entries
    ]
    if fill_measures != [("_Shortlist", "Tier Colour")]:
        problems.append(f"scatter dataPoint fill binds {fill_measures}, not _Shortlist[Tier Colour]")
    markers = properties(visual, "markers")
    if (
        literal(markers.get("transparency")) != "0D"
        or literal(markers.get("borderShow")) != "true"
        or literal(markers.get("borderTransparency")) != "0D"
    ):
        problems.append("scatter markers are not opaque with an opaque border")
    subtitle = container_properties(visual, "subTitle")
    if literal(subtitle.get("show")) != "true" or measure_name(
        subtitle.get("text", {}).get("expr", {})
    ) != ("_Shortlist", "Tradeoff Scatter Note"):
        problems.append("scatter subTitle does not bind _Shortlist[Tradeoff Scatter Note]")
    return problems


def interaction_problems(page: dict, visuals: list[dict]) -> list[str]:
    """Table and scatter cross-filter dossier, Earth bars and Showing, leave each other and the
    flag bar alone, and the flag bar filters table, scatter, dossier, Earth bars and Showing."""
    kinds = {
        (entry["source"], entry["target"]): entry["type"]
        for entry in page.get("visualInteractions", [])
    }
    expected = {
        (RANKED_TABLE, TRADEOFF_SCATTER): NO_FILTER,
        (TRADEOFF_SCATTER, RANKED_TABLE): NO_FILTER,
        (RANKED_TABLE, FLAG_BAR): NO_FILTER,
        (TRADEOFF_SCATTER, FLAG_BAR): NO_FILTER,
        (FLAG_BAR, RANKED_TABLE): DATA_FILTER,
        (FLAG_BAR, TRADEOFF_SCATTER): DATA_FILTER,
    }
    for source in (RANKED_TABLE, TRADEOFF_SCATTER, FLAG_BAR):
        for target in SHOWN:
            expected[(source, target)] = DATA_FILTER
    for visual in visuals:
        name = visual["name"]
        if visual["visual"]["visualType"] == "shape" or name == EARTH_BARS:
            continue
        expected[(EARTH_BARS, name)] = NO_FILTER
    return [
        f"{source} -> {target}: {kinds.get((source, target), 'the default')}, not {kind}"
        for (source, target), kind in sorted(expected.items())
        if kinds.get((source, target)) != kind
    ]


def model_tier_palette() -> tuple[list[dict], list[dict]]:
    """Build the 4 tier rows from _Shortlist.tmdl and _Measures.tmdl to verify symbols and role hexes."""
    shortlist_tmdl = (MODEL_DEFINITION / "tables" / "_Shortlist.tmdl").read_text(
        encoding="utf-8"
    )
    measures_tmdl = (MODEL_DEFINITION / "tables" / "_Measures.tmdl").read_text(
        encoding="utf-8"
    )
    roles = {
        value.upper()
        for value in load(ROOT / "theme" / "roles.json")["roles"].values()
    }
    text_block = shortlist_tmdl.split("measure 'Seat Verdict Text Colour' =")[1].split(
        "displayFolder:"
    )[0]
    fill_block = shortlist_tmdl.split("measure 'Tier Colour' =")[1].split(
        "displayFolder:"
    )[0]
    symbol_block = measures_tmdl.split("measure 'Tier Symbol' =")[1].split(
        "displayFolder:"
    )[0]
    pair = re.compile(r'"([^"]+)",\s*"([^"]+)"')
    text_hex = dict(pair.findall(text_block))
    fill_hex = dict(pair.findall(fill_block))
    symbols = dict(pair.findall(symbol_block))
    tiers = [tier for tier, _ in TIER_COUNTS]
    assert set(text_hex.values()) <= roles
    assert set(fill_hex.values()) <= roles
    table_rows = [
        {
            "ShortlistRank": rank,
            "verdict": f"{symbols[tier]} {tier}",
            "verdict_colour": text_hex[tier],
        }
        for rank, tier in enumerate(tiers, start=1)
    ]
    scatter_rows = [
        {
            "ShortlistRank": rank,
            "ActionTier": tier,
            "colour": fill_hex[tier],
        }
        for rank, tier in enumerate(tiers, start=1)
    ]
    return table_rows, scatter_rows


def tier_colour_problems(table_rows: list[dict], scatter_rows: list[dict]) -> list[str]:
    """Rows match exact tier symbols, accessible text colours and scatter colours from theme/roles.json."""
    problems = []
    expected_ranks = list(range(1, len(table_rows) + 1))
    if [row["ShortlistRank"] for row in table_rows] != expected_ranks:
        problems.append(
            f"table ranks are {[row['ShortlistRank'] for row in table_rows]}, not {expected_ranks}"
        )
    if [row["ShortlistRank"] for row in scatter_rows] != expected_ranks:
        problems.append(
            f"scatter ranks are {[row['ShortlistRank'] for row in scatter_rows]}, not {expected_ranks}"
        )
    for t_row, s_row in zip(table_rows, scatter_rows, strict=True):
        tier = s_row["ActionTier"]
        expected_verdict = f"{TIER_SYMBOL[tier]} {tier}"
        if t_row["verdict"] != expected_verdict:
            problems.append(
                f"rank {t_row['ShortlistRank']} verdict is {t_row['verdict']!r}, not {expected_verdict!r}"
            )
        expected_text_hex = card_colour(VERDICT_TEXT_COLOUR[tier])
        if t_row["verdict_colour"] != expected_text_hex:
            problems.append(
                f"rank {t_row['ShortlistRank']} text colour is {t_row['verdict_colour']}, not {expected_text_hex}"
            )
        expected_fill_hex = card_colour(TIER_COLOUR[tier])
        if s_row["colour"] != expected_fill_hex:
            problems.append(
                f"rank {s_row['ShortlistRank']} scatter colour is {s_row['colour']}, not {expected_fill_hex}"
            )
    return problems


def layout_and_ask_problems(visuals: list[dict]) -> list[str]:
    """Every data visual sits at least 16 px inside its card, dossier binds Seat Shown Name
    without overlapping Earth bars, and The Ask binds _Measures[The Ask]."""
    named = {visual["name"]: visual for visual in visuals}
    problems = []
    card_pairs = (
        (RANKED_TABLE, TABLE_CARD),
        (TRADEOFF_SCATTER, SCATTER_CARD),
        (FLAG_BAR, FLAG_CARD),
        (PANEL, DOSSIER_CARD),
        (EARTH_BARS, DOSSIER_CARD),
        (THE_ASK, ASK_CARD),
    )
    for child, parent in card_pairs:
        if not padded_inside(box(named[child]), box(named[parent])):
            problems.append(
                f"{child} {box(named[child])} lacks {CARD_PADDING} px padding inside {parent} {box(named[parent])}"
            )
    if overlaps(box(named[PANEL]), box(named[EARTH_BARS])):
        problems.append("dossier textbox and Earth bars overlap")
    panel_measures = {
        measure_name(run["value"]["expr"])
        for para in properties(named[PANEL], "general").get("paragraphs", [])
        for run in para.get("textRuns", [])
        if isinstance(run.get("value"), dict)
    }
    if ("_Shortlist", "Seat Shown Name") not in panel_measures:
        problems.append("dossier does not bind _Shortlist[Seat Shown Name]")
    ask_measures = {
        measure_name(run["value"]["expr"])
        for para in properties(named[THE_ASK], "general").get("paragraphs", [])
        for run in para.get("textRuns", [])
        if isinstance(run.get("value"), dict)
    }
    if ask_measures != {("_Measures", "The Ask")}:
        problems.append(f"The Ask binds {ask_measures}, not _Measures[The Ask]")
    return problems


def test_the_shortlist_is_the_drill_landing_with_keep_all_filters_off():
    page, _ = shortlist()
    assert drill_problems(page) == []


def test_drill_rule_fails_keep_all_filters_another_field_a_saved_value_and_no_binding():
    page, _ = shortlist()
    saved = copy.deepcopy(page)
    saved["filterConfig"]["filters"][0]["filter"] = {"Version": 2}
    assert drill_problems(saved) == ["The Shortlist's drill filter keeps a saved value"]
    keeping = copy.deepcopy(page)
    keeping["pageBinding"]["acceptsFilterContext"] = "All"
    assert drill_problems(keeping) == ["The Shortlist keeps all filters on a drill"]
    moved = copy.deepcopy(page)
    moved["pageBinding"]["parameters"][0]["fieldExpr"]["Column"]["Property"] = (
        "PlanetKey"
    )
    assert drill_problems(moved) == [
        f"The Shortlist's drill binds [('FactPlanet', 'PlanetKey')], not {[DRILL_FIELD]}"
    ]
    plain = {key: value for key, value in page.items() if key != "pageBinding"}
    assert "The Shortlist is not a drill-through page" in drill_problems(plain)


def test_every_button_routes_to_three_tests_with_the_ctrl_click_tooltip():
    _, visuals = shortlist()
    assert route_problems(visuals, page_ids()) == []


def test_route_rule_fails_a_back_button_another_page_and_a_missing_tooltip():
    _, visuals = shortlist()
    ids = page_ids()
    [button] = [v for v in visuals if v["visual"]["visualType"] == "actionButton"]
    back = copy.deepcopy(button)
    back["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]["type"] = {
        "expr": {"Literal": {"Value": "'Back'"}}
    }
    assert route_problems([back], ids)[0].startswith(
        f"{button['name']} is not a page route"
    )
    census = copy.deepcopy(button)
    census["visual"]["visualContainerObjects"]["visualLink"][0]["properties"][
        "navigationSection"
    ] = {"expr": {"Literal": {"Value": f"'{ids['The Census']}'"}}}
    assert route_problems([census], ids) == [
        f"{button['name']} goes to '{ids['The Census']}', not '{ids[THREE_TESTS]}'"
    ]
    quiet = copy.deepcopy(button)
    del quiet["visual"]["visualContainerObjects"]["visualLink"][0]["properties"][
        "tooltip"
    ]
    assert route_problems([quiet], ids) == [f"{button['name']} has the tooltip None"]
    assert route_problems([], ids) == ["The Shortlist has no route to The method"]


def test_the_flag_bar_sits_on_seat_flag():
    _, visuals = shortlist()
    assert flag_problems(visuals) == []


def test_flag_rule_fails_a_flag_bar_on_another_table():
    _, visuals = shortlist()
    moved = copy.deepcopy(visuals)
    [flag] = [v for v in moved if v["name"] == FLAG_BAR]
    projection = flag["visual"]["query"]["queryState"]["Category"]["projections"][0]
    projection["field"]["Column"]["Expression"]["SourceRef"]["Entity"] = "FactPlanet"
    assert flag_problems(moved) == [
        f"the flag bar sits on [('FactPlanet', 'Flag')], not {[FLAG_FIELD]}"
    ]


def test_ranked_table_has_all_9_columns_no_scroll_and_conditional_tier_colour():
    _, visuals = shortlist()
    [table] = [v for v in visuals if v["name"] == RANKED_TABLE]
    assert ranked_table_problems(table) == []


def test_ranked_table_rule_fails_dropped_column_wrong_sort_wrap_width_totals_and_colour():
    _, visuals = shortlist()
    [table] = [copy.deepcopy(v) for v in visuals if v["name"] == RANKED_TABLE]
    table["visual"]["query"]["queryState"]["Values"]["projections"].pop()
    table["visual"]["query"]["sortDefinition"]["sort"][0]["direction"] = "Descending"
    table["visual"]["objects"]["values"][0]["properties"]["wordWrap"] = {
        "expr": {"Literal": {"Value": "true"}}
    }
    table["visual"]["objects"]["total"][0]["properties"]["totals"] = {
        "expr": {"Literal": {"Value": "true"}}
    }
    table["visual"]["objects"]["columnWidth"][1]["properties"]["value"] = {
        "expr": {"Literal": {"Value": "300D"}}
    }
    table["visual"]["objects"]["values"].pop()
    problems = ranked_table_problems(table)
    assert len(problems) == 6


def test_tradeoff_scatter_has_log_distance_opaque_venus_line_and_note_subtitle():
    _, visuals = shortlist()
    [scatter] = [v for v in visuals if v["name"] == TRADEOFF_SCATTER]
    assert tradeoff_scatter_problems(scatter) == []


def test_tradeoff_scatter_rule_fails_linear_axis_faint_venus_line_and_bad_domain():
    _, visuals = shortlist()
    [scatter] = [copy.deepcopy(v) for v in visuals if v["name"] == TRADEOFF_SCATTER]
    scatter["visual"]["objects"]["categoryAxis"][0]["properties"]["logAxisScale"] = {
        "expr": {"Literal": {"Value": "false"}}
    }
    scatter["visual"]["objects"]["y1AxisReferenceLine"][0]["properties"][
        "transparency"
    ] = {"expr": {"Literal": {"Value": "50D"}}}
    scatter["visual"]["objects"]["valueAxis"][0]["properties"]["start"] = {
        "expr": {"Literal": {"Value": "0.0D"}}
    }
    problems = tradeoff_scatter_problems(scatter)
    assert len(problems) == 3


def test_only_the_ranked_table_and_tradeoff_scatter_open_the_planet_card():
    _, visuals = shortlist()
    ids = page_ids()
    _, found = page_set()
    assert tooltip_problems(placed_visuals(), found, TOOLTIP_LAYERS) == []
    assert card_layers(visuals, ids[PLANET_CARD]) == sorted(
        [RANKED_TABLE, TRADEOFF_SCATTER]
    )


def test_card_layer_rule_fails_a_third_visual_with_the_planet_card():
    _, visuals = shortlist()
    ids = page_ids()
    planted = copy.deepcopy(visuals)
    [flag] = [v for v in planted if v["name"] == FLAG_BAR]
    [table] = [v for v in planted if v["name"] == RANKED_TABLE]
    flag["visual"]["visualContainerObjects"]["visualTooltip"] = copy.deepcopy(
        table["visual"]["visualContainerObjects"]["visualTooltip"]
    )
    assert card_layers(planted, ids[PLANET_CARD]) == sorted(
        [RANKED_TABLE, TRADEOFF_SCATTER, FLAG_BAR]
    )


def test_interactions_keep_all_21_in_table_and_scatter_while_updating_dossier():
    page, visuals = shortlist()
    assert interaction_problems(page, visuals) == []


def test_interaction_rule_fails_each_changed_pair():
    page, visuals = shortlist()
    changed = {
        (RANKED_TABLE, TRADEOFF_SCATTER): DATA_FILTER,
        (TRADEOFF_SCATTER, RANKED_TABLE): DATA_FILTER,
        (RANKED_TABLE, FLAG_BAR): DATA_FILTER,
        (FLAG_BAR, RANKED_TABLE): NO_FILTER,
        (RANKED_TABLE, PANEL): NO_FILTER,
    }
    planted = copy.deepcopy(page)
    for entry in planted["visualInteractions"]:
        if (entry["source"], entry["target"]) in changed:
            entry["type"] = changed[(entry["source"], entry["target"])]
    flipped = {NO_FILTER: DATA_FILTER, DATA_FILTER: NO_FILTER}
    assert interaction_problems(planted, visuals) == sorted(
        f"{source} -> {target}: {kind}, not {flipped[kind]}"
        for (source, target), kind in changed.items()
    )


def test_all_four_tiers_have_exact_symbols_and_colours_from_theme_roles():
    table_rows, scatter_rows = model_tier_palette()
    assert tier_colour_problems(table_rows, scatter_rows) == []


def test_tier_colour_rule_fails_planted_blue_or_wrong_symbol():
    table_rows, scatter_rows = model_tier_palette()
    planted_table = copy.deepcopy(table_rows)
    planted_scatter = copy.deepcopy(scatter_rows)
    planted_table[1]["verdict_colour"] = "#2A33EA"
    planted_scatter[3]["colour"] = "#2A33EA"
    planted_table[0]["verdict"] = "● Observe now"
    problems = tier_colour_problems(planted_table, planted_scatter)
    assert len(problems) == 3


def test_cards_keep_16_px_padding_and_bind_dossier_and_the_ask():
    _, visuals = shortlist()
    assert layout_and_ask_problems(visuals) == []


def test_layout_rule_fails_cramped_padding_and_missing_the_ask_binding():
    _, visuals = shortlist()
    planted = copy.deepcopy(visuals)
    [table] = [v for v in planted if v["name"] == RANKED_TABLE]
    table["position"]["x"] = 100
    [ask] = [v for v in planted if v["name"] == THE_ASK]
    ask["visual"]["objects"]["general"][0]["properties"]["paragraphs"][0][
        "textRuns"
    ] = [{"value": "Static ask text"}]
    problems = layout_and_ask_problems(planted)
    assert len(problems) == 2


def panel_fit_problems(rows: list[dict]) -> list[str]:
    """Every row in The Shortlist's seat panel fits on one line."""
    problems = []
    for row in rows:
        for field in PANEL_LINE_FIELDS:
            text = row.get(field)
            if text is not None and len(text) > PANEL_LINE_LIMIT:
                problems.append(
                    f"{row['state']} {field}: {len(text)} chars exceeds {PANEL_LINE_LIMIT}: {text!r}"
                )
    return problems


def test_every_seat_panel_line_fits_on_one_line_across_all_21_seats():
    rows = exported("shortlist-panel")
    seat_rows = [row for row in rows if row["step"] >= 11]
    assert len(seat_rows) == 21
    problems = panel_fit_problems(rows)
    assert not problems, "\n".join(problems)


def test_panel_fit_rule_fails_an_over_long_zone_line():
    long = "In the zone: very likely, >99% (0.24 of the way across its zone)"
    problems = panel_fit_problems([{"state": "seat TRAPPIST-1 e", "zone": long}])
    assert problems == [
        f"seat TRAPPIST-1 e zone: {len(long)} chars exceeds {PANEL_LINE_LIMIT}: {long!r}"
    ]


def test_alt_seat_panel_is_exported_for_all_21_seats():
    seat_rows = [row for row in exported("shortlist-panel") if row["step"] >= 11]
    assert len(seat_rows) == 21
    missing = [row["state"] for row in seat_rows if not row.get("alt")]
    assert not missing, f"missing Alt Seat Panel for: {missing}"


def test_kepler_62_f_labels_literal_zero_starlight_error_everywhere():
    [ranked] = [
        row
        for row in exported("shortlist-ranked-table")
        if row["PlanetName"] == "Kepler-62 f"
    ]
    assert ranked["zone_chance"] == "error given as 0"
    assert "100%" not in ranked["zone_chance"]

    flags = exported("shortlist-flag-bar")
    [flag_four] = [row for row in flags if row["FlagOrder"] == 4]
    assert flag_four["Flag"] == "Starlight error given as 0"
    assert flag_four["planets"] == 1
    assert all(row["Flag"] != "Starlight error not recorded" for row in flags)

    [panel] = [
        row
        for row in exported("shortlist-panel")
        if row["state"] == "seat Kepler-62 f"
    ]
    assert panel["zone"] == "Zone: error given as 0, at 0.59 from hot"
    assert panel["note"] == "Starlight error given as 0"
    assert panel["starlight"] == "Starlight: 0.50 × Earth's, error given as 0"

    [candidate] = [
        row
        for row in exported("candidate-columns")
        if row["PlanetName"] == "Kepler-62 f"
    ]
    assert candidate["ChanceInZone"] is None
    assert candidate["ZoneChanceBand"] == "error given as 0"
    assert candidate["TierReason"] == "Starlight error given as 0"


def evidence_label_problems(rows: list[dict]) -> list[str]:
    """Every non-blank seat panel evidence line and its alt text use Evidence needed and no
    retired label."""
    problems = []
    for row in rows:
        settle = row.get("settle")
        alt = row.get("alt") or ""
        if settle is not None:
            if not settle.startswith(EVIDENCE_PREFIX):
                problems.append(
                    f"{row['state']} settle does not start with {EVIDENCE_PREFIX!r}: {settle!r}"
                )
            if EVIDENCE_PREFIX not in alt:
                problems.append(
                    f"{row['state']} alt does not contain {EVIDENCE_PREFIX!r}: {alt!r}"
                )
        for text_name, text in (("settle", settle or ""), ("alt", alt)):
            for retired in OLD_SETTLING_LABELS:
                if retired in text:
                    problems.append(
                        f"{row['state']} {text_name} still holds retired label {retired!r}: {text!r}"
                    )
    return problems


def test_shortlist_model_and_recount_use_evidence_needed_label():
    shortlist_tmdl = (MODEL_DEFINITION / "tables" / "_Shortlist.tmdl").read_text(
        encoding="utf-8"
    )
    measure_block = shortlist_tmdl.split("measure 'Seat Settling Text' =")[1].split(
        "displayFolder:"
    )[0]
    assert f'"{EVIDENCE_PREFIX}"' in measure_block
    for retired in OLD_SETTLING_LABELS:
        assert retired not in measure_block
    recounted = json.loads(RECOUNT_RESULTS.read_text(encoding="utf-8"))["results"][
        "shortlist-panel"
    ]
    seat_rows = [row for row in recounted if row["step"] >= 11]
    assert len(seat_rows) == 21
    assert evidence_label_problems(recounted) == []
    assert panel_fit_problems(recounted) == []
    planted = [
        {
            "state": "seat TOI-700 d",
            "settle": "To settle: starlight",
            "alt": "Rank 6, TOI-700 d. To settle: starlight",
        }
    ]
    problems = evidence_label_problems(planted)
    assert len(problems) == 4


def test_exported_shortlist_panel_uses_evidence_needed_label():
    rows = exported("shortlist-panel")
    problems = evidence_label_problems(rows)
    assert not problems, "\n".join(problems)
