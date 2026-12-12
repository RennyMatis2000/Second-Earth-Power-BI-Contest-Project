import copy
import json
import re

from test_contrast import colour as role_colour
from test_contrast import contrast
from test_report_lint import (
    MODEL_DEFINITION,
    ROOT,
    box,
    label,
    literal,
    load,
    page_visuals,
    pages,
    registry_entries,
    visible_pages,
)
from write_results import DAX_RESULTS

SCATTER = "scatterChart"
MIN_POINT_LIMIT = 10000
POINTS = "points"
PLOTTED_ROWS = "plotted_rows"
DISTINCT_DETAILS = "distinct_details"
ROLES = load(ROOT / "theme" / "roles.json")
GHOST_COLOUR = ROLES["roles"]["ghost"].upper()
DARK_GHOST_COLOUR = ROLES["roles"]["grey"].upper()
CANVAS = ROLES["roles"]["canvas"].upper()
PAPER = ROLES["roles"]["paper"].upper()
INK = ROLES["roles"]["ink"].upper()
RING = role_colour("band:ring")
CENSUS_PAGE = "e2a0c3n5u5s0000p0001"
DARK_GROUND_PAGES = {CENSUS_PAGE}
CENSUS_LAYER_GROUNDS = {
    "c3n5u5s00000000v0002": (("paper", PAPER), ("ink", INK)),
    "c3n5u5s00000000v0003": (("ring", RING), ("ink", INK)),
    "c3n5u5s00000000v0004": (("ink", INK), ("ring", RING)),
    "c3n5u5s00000000v0005": (("ring", RING),),
    "c3n5u5s00000000v0006": (("ink", INK), ("ring", RING)),
    "c3n5u5s00000000v0007": (("ink", INK), ("ring", RING)),
    "c3n5u5s00000000v0008": (("ring", RING),),
}
MARK = ROLES["minimum"]["mark"]
PLANET_CARD = "Planet card"
SHORT_CARD = "planet-card-outside-21"
THE_21_TABLE = "SeatPoint"
SUN_TABLE = "SunPlanet"
RANK_COLUMN = ("FactPlanet", "ShortlistRank")
ORDER = ("ghost", "plotted", "21", "Sun's planets", "ring", "hit")
CONTEXT = "plotted"
CLICK_TARGETS = ("plotted", "hit")
NO_FILTER = "NoFilter"
NOT_SELECTING = {
    "actionButton",
    "basicShape",
    "card",
    "cardVisual",
    "image",
    "pageNavigator",
    "shape",
    "textbox",
}
DEFAULT_TRANSPARENCY = 15.0
FIT = "'Stretch'"
RELATED_COLUMN = re.compile(r"^\t(?:fromColumn|toColumn):\s*('(?:[^']|'')*'|[^.\s]+)\.")


def page_layers() -> list[tuple[str, dict]]:
    """Every visual on a visible page, decorative layers and hidden ones included."""
    return [
        (page["name"], visual)
        for folder, page in visible_pages()
        for visual in page_visuals(folder)
    ]


def keeps_layer_order(visual: dict) -> bool:
    general = visual["visual"].get("visualContainerObjects", {}).get("general", [])
    return any(
        literal(entry.get("properties", {}).get("keepLayerOrder")) == "true"
        for entry in general
    )


def layer_order_problems(placed: list[tuple[str, dict]]) -> list[str]:
    """Desktop brings a clicked or focused visual to the front unless it keeps its layer order,
    which would hide the labels and layers drawn over it, so every visual keeps it."""
    return [
        f"{label(page, visual)} does not keep its layer order"
        for page, visual in placed
        if not keeps_layer_order(visual)
    ]


def first_properties(visual: dict, name: str) -> dict:
    entries = visual["visual"].get("objects", {}).get(name, [{}])
    return entries[0].get("properties", {}) if entries else {}


def point_limit(visual: dict) -> int:
    value = literal(first_properties(visual, "general").get("dataVolume")) or "0"
    return int(value.rstrip("L"))


def is_scatter(visual: dict) -> bool:
    return visual["visual"]["visualType"] == SCATTER


def number(prop, default: float) -> float:
    value = literal(prop)
    return default if value is None else float(value.rstrip("DL"))


def projections(visual: dict, role: str) -> list[dict]:
    state = visual["visual"].get("query", {}).get("queryState", {})
    return state.get(role, {}).get("projections", [])


def column_entities(visual: dict) -> set[str]:
    state = visual["visual"].get("query", {}).get("queryState", {})
    return {
        projection["field"]["Column"]["Expression"]["SourceRef"]["Entity"]
        for role in state.values()
        for projection in role.get("projections", [])
        if "Column" in projection["field"]
    }


def keeps_ranked_rows(condition: dict) -> bool:
    comparison = condition.get("Not", {}).get("Expression", {}).get("Comparison", {})
    right = comparison.get("Right", {}).get("Literal", {}).get("Value")
    return comparison.get("ComparisonKind") == 0 and right == "null"


def ranked_only(visual: dict) -> bool:
    """A filter keeping the rows whose FactPlanet[ShortlistRank] is not blank: the 21."""
    for entry in visual.get("filterConfig", {}).get("filters", []):
        column = entry.get("field", {}).get("Column", {})
        entity = column.get("Expression", {}).get("SourceRef", {}).get("Entity")
        if (entity, column.get("Property")) != RANK_COLUMN:
            continue
        where = entry.get("filter", {}).get("Where", [])
        if any(keeps_ranked_rows(clause.get("Condition", {})) for clause in where):
            return True
    return False


def limited_to_21(visual: dict) -> bool:
    """Rows from SeatPoint (the 21) only, or a filter keeping only the ranked planets."""
    entities = column_entities(visual)
    return bool(entities) and entities <= {THE_21_TABLE} or ranked_only(visual)


def fill_colour(visual: dict) -> str | None:
    """The layer's literal marker colour, or None when a measure or the theme picks it."""
    for entry in visual["visual"].get("objects", {}).get("dataPoint", []):
        if "selector" in entry and "dataViewWildcard" not in entry["selector"]:
            continue
        for name in ("defaultColor", "fill"):
            value = literal(
                entry.get("properties", {}).get(name, {}).get("solid", {}).get("color")
            )
            if value:
                return value.strip("'").upper()
    return None


def draws_border(visual: dict) -> bool:
    drawn = first_properties(visual, "markers")
    shown = literal(drawn.get("borderShow")) == "true"
    return shown and number(drawn.get("borderTransparency"), 0) < 100


def layer_role(visual: dict, page: str = "") -> str:
    """Where a scatter sits in its stack: a hit layer draws nothing, a ring draws only its
    outline, the Sun's planets come from SunPlanet, the 21 are limited to the ranked planets, a
    ghost wears the ghost colour (or grey on a dark-ground page), and every other layer is
    plotted points or their context."""
    fill = number(
        first_properties(visual, "markers").get("transparency"), DEFAULT_TRANSPARENCY
    )
    if fill >= 100:
        return "ring" if draws_border(visual) else "hit"
    if SUN_TABLE in column_entities(visual):
        return "Sun's planets"
    if limited_to_21(visual):
        return "21"
    ghost = DARK_GHOST_COLOUR if page in DARK_GROUND_PAGES else GHOST_COLOUR
    if fill_colour(visual) == ghost:
        return "ghost"
    return CONTEXT


def stacks(placed: list[dict]) -> list[list[dict]]:
    """Scatters sharing one box, bottom to top."""
    found: dict[tuple, list[dict]] = {}
    for visual in placed:
        if is_scatter(visual):
            found.setdefault(box(visual), []).append(visual)
    return [
        sorted(layers, key=lambda layer: layer["position"]["z"])
        for layers in found.values()
        if len(layers) > 1
    ]


def stack_problems(page: str, layers: list[dict]) -> list[str]:
    """Bottom to top, as architecture.md's mechanism 2 stacks them: ghost, plotted, the 21, the
    Sun's planets, ring, then a hit layer that draws nothing. Desktop gives every click and hover
    in a stack's box to its top visual, so the top layer is the plotted or hit layer; a ring on
    top would take them all."""
    problems = []
    named = [(layer_role(layer, page), layer) for layer in layers]
    for index, (role, layer) in enumerate(named):
        for other_role, other in named[index + 1 :]:
            z, other_z = layer["position"]["z"], other["position"]["z"]
            if z == other_z:
                problems.append(
                    f"{page}: {label(page, layer)} and {label(page, other)} share z {z}"
                )
            elif ORDER.index(role) > ORDER.index(other_role):
                problems.append(
                    f"{page}: the {other_role} layer {other['name']} (z {other_z}) is drawn "
                    f"over the {role} layer {layer['name']} (z {z})"
                )
    top_role, top = named[-1]
    if top_role not in CLICK_TARGETS:
        problems.append(
            f"{page}: the top layer {top['name']} is the {top_role} layer, which takes every "
            "click and hover in the box; a plotted or hit layer goes on top"
        )
    return problems


def related_tables(definition=MODEL_DEFINITION) -> set[str]:
    text = (definition / "relationships.tmdl").read_text(encoding="utf-8")
    return {
        found.group(1).strip("'").replace("''", "'")
        for found in map(RELATED_COLUMN.match, text.splitlines())
        if found
    }


def moves_only(visual: dict, related: set[str]) -> bool:
    """A control on tables in no relationship (the arrangement) moves points through measures and
    filters no rows, so it keeps its default interaction with the ghost."""
    entities = column_entities(visual)
    return bool(entities) and not entities & related


def ghost_problems(
    page: str, placed: list[dict], interactions: list[dict], related: set[str]
) -> list[str]:
    """Every control and layer that can select reaches each ghost with NoFilter, so the ghost
    keeps all its points drawn whatever a reader clicks."""
    kinds = {
        (entry["source"], entry["target"]): entry["type"] for entry in interactions
    }
    problems = []
    ghosts = [v for v in placed if is_scatter(v) and layer_role(v, page) == "ghost"]
    for ghost in ghosts:
        for source in placed:
            if source is ghost or source["visual"]["visualType"] in NOT_SELECTING:
                continue
            if moves_only(source, related):
                continue
            kind = kinds.get((source["name"], ghost["name"]))
            if kind != NO_FILTER:
                problems.append(
                    f"{label(page, source)} -> ghost {ghost['name']}: "
                    f"{kind or 'the default filter'}, not {NO_FILTER}"
                )
    return problems


def blend(colour: str, transparency: float, ground: str = CANVAS) -> str:
    """A colour drawn at a transparency over a ground colour."""
    alpha = 1 - transparency / 100
    channels = [int(colour[i : i + 2], 16) for i in (1, 3, 5)]
    base = [int(ground[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(
        f"{round(c * alpha + b * (1 - alpha)):02X}" for c, b in zip(channels, base)
    )


def mark_grounds(page: str, visual: dict) -> tuple[tuple[str, str], ...]:
    """Every ground a scatter layer's marks actually sit on: white and paper on light pages,
    and on The Census paper for layers reaching outside the r=413 disc, ink for the dark disc
    and ring for the gouache habitable zone."""
    if page in DARK_GROUND_PAGES:
        return CENSUS_LAYER_GROUNDS.get(
            visual["name"], (("paper", PAPER), ("ink", INK))
        )
    return (("white", CANVAS), ("paper", PAPER))


def mark_problems(page: str, visual: dict) -> list[str]:
    """A drawn layer's fill or border, after its transparency, meets 3:1 on every ground it is
    drawn on; Desktop draws markers 15% transparent when a layer sets no transparency. A fill
    bound to a measure takes role colours, which test_contrast checks, so it is drawn opaque.
    The ghost is decorative and a hit layer draws nothing."""
    if layer_role(visual, page) in ("ghost", "hit"):
        return []
    where = label(page, visual)
    drawn = first_properties(visual, "markers")
    parts = []
    fill_transparency = number(drawn.get("transparency"), DEFAULT_TRANSPARENCY)
    if fill_transparency < 100:
        parts.append(("fill", fill_colour(visual), fill_transparency))
    if draws_border(visual):
        border = literal(drawn.get("borderColor", {}).get("solid", {}).get("color"))
        colour = border.strip("'").upper() if border else fill_colour(visual)
        parts.append(("border", colour, number(drawn.get("borderTransparency"), 0)))
    measured = [(part, t) for part, colour, t in parts if colour is None]
    problems = [
        f"{where}: its {part} takes a measure's colour drawn {t:g}% transparent, not opaque"
        for part, t in measured
        if t
    ]
    if problems or measured:
        return problems
    for ground_name, ground in mark_grounds(page, visual):
        shown = [
            (
                part,
                colour,
                t,
                blend(colour, t, ground),
                contrast(blend(colour, t, ground), ground),
            )
            for part, colour, t in parts
        ]
        if not any(ratio >= MARK for *_, ratio in shown):
            drawn_as = ", ".join(
                f"{part} {colour} at {t:g}% draws as {blended} {ratio:.2f}:1"
                for part, colour, t, blended, ratio in shown
            )
            problems.append(
                f"{where}: {drawn_as or 'nothing drawn'}, under {MARK}:1 on {ground_name}"
            )
    return problems


def details_problems(page: str, visual: dict) -> list[str]:
    """One Details field and no Legend, so each row is one point and the point count is the
    count of distinct Details values."""
    where = label(page, visual)
    problems = []
    details = projections(visual, "Category")
    if len(details) != 1:
        problems.append(f"{where}: {len(details)} Details fields, not one")
    if projections(visual, "Series"):
        problems.append(f"{where}: a Legend (Series) field splits its points")
    return problems


def fit_problems(page: str, visual: dict) -> list[str]:
    """A plot-area image fits "Stretch", so its extent is the axis range; "Fill" crops it."""
    problems = []
    for entry in visual["visual"].get("objects", {}).get("plotArea", []):
        properties = entry.get("properties", {})
        fit = literal(properties.get("fit"))
        if "image" in properties and fit != FIT:
            problems.append(
                f"{label(page, visual)}: its plot-area image fits {fit}, not {FIT}"
            )
    return problems


def tooltip_entries(visual: dict) -> list[dict]:
    containers = visual["visual"].get("visualContainerObjects", {})
    return [
        entry.get("properties", {}) for entry in containers.get("visualTooltip", [])
    ]


def opens(visual: dict, section: str) -> bool:
    return any(
        literal(entry.get("show")) == "true"
        and literal(entry.get("section")) == section
        for entry in tooltip_entries(visual)
    )


def card_section() -> str:
    [name] = [page["name"] for _, page in pages() if page["displayName"] == PLANET_CARD]
    return f"'{name}'"


def short_card_problems(rows: list[dict]) -> list[str]:
    """The export of the Planet card over every placed planet outside the 21: each card names
    its own planet and shows the short card, and none falls back to seat 1."""
    if not rows:
        return [f"no {SHORT_CARD} export shows the card for planets outside the 21"]
    problems = []
    for row in rows:
        outside = row.get("outside") or 0
        if not outside:
            problems.append(f"{SHORT_CARD} holds no planet outside the 21")
            continue
        if row.get("own_name") != outside:
            problems.append(
                f"{outside - (row.get('own_name') or 0)} of {outside} cards outside the 21 "
                "name another planet"
            )
        if row.get("short") != outside:
            problems.append(
                f"{outside - (row.get('short') or 0)} of {outside} cards outside the 21 "
                "are not the short card"
            )
        if row.get("seat_1"):
            problems.append(
                f"{row['seat_1']} of {outside} cards outside the 21 fall back to seat 1"
            )
    return problems


def card_page() -> tuple[str, list[dict]]:
    [(folder, page)] = [
        (folder, page) for folder, page in pages() if page["displayName"] == PLANET_CARD
    ]
    return page["name"], page_visuals(folder)


def solid_colour(fill) -> str | None:
    if not isinstance(fill, dict):
        return None
    return literal(fill.get("solid", {}).get("color"))


def short_card_text_problems(page: str, visuals: list[dict]) -> list[str]:
    """Ink the Planet card draws whatever planet it shows, so a short card would show it under
    the star line too: a table's column headers and their rule, which a table draws even with no
    rows, unless the words and the rule are drawn in the headers' own background colour; a
    textbox run that is not a measure; and a shape with a fixed fill or an outline. The words
    and rules over the 21's rows come from measures blank or white on a short card."""
    problems = []
    for visual in visuals:
        where = label(page, visual)
        objects = visual["visual"].get("objects", {})
        if visual["visual"]["visualType"] == "tableEx":
            header = (objects.get("columnHeaders") or [{}])[0].get("properties", {})
            font = solid_colour(header.get("fontColor"))
            if font is None or font != solid_colour(header.get("backColor")):
                problems.append(f"{where} draws its column headers on the short card")
            values = (objects.get("values") or [{}])[0].get("properties", {})
            hidden_rule = literal(header.get("outlineStyle")) == "0D" or solid_colour(
                header.get("outlineColor")
            ) == solid_colour(header.get("backColor"))
            if not hidden_rule or literal(values.get("outlineStyle")) not in (
                None,
                "0D",
            ):
                problems.append(
                    f"{where} draws a rule under its headers on the short card"
                )
        if visual["visual"]["visualType"] == "shape":
            fill = (objects.get("fill") or [{}])[0].get("properties", {})
            outline = (objects.get("outline") or [{}])[0].get("properties", {})
            if (
                solid_colour(fill.get("fillColor"))
                or literal(outline.get("show")) != "false"
            ):
                problems.append(f"{where} draws a fixed shape on the short card")
        problems += [
            f"{where} draws {run['value']!r} on the short card"
            for general in objects.get("general", [])
            for paragraph in general.get("properties", {}).get("paragraphs", [])
            for run in paragraph.get("textRuns", [])
            if isinstance(run.get("value"), str) and run["value"].strip()
        ]
    return problems


def card_problems(
    page: str, visual: dict, section: str, short_cards: list[dict] = ()
) -> list[str]:
    """The Planet card opens over rows limited to the 21, or from a hit layer over every planet
    when each planet outside the 21 gets its own short card and none falls back to seat 1
    (short_cards, the SHORT_CARD export's rows); every other scatter layer, ghost and context
    alike, shows no tooltip."""
    where = label(page, visual)
    if opens(visual, section):
        if limited_to_21(visual):
            return []
        if layer_role(visual) == "hit":
            return [
                f"{where} opens the {PLANET_CARD} over planets outside the 21, but {problem}"
                for problem in short_card_problems(list(short_cards))
            ]
        return [
            f"{where} opens the {PLANET_CARD}, but its rows are not limited to the 21"
        ]
    off = [literal(entry.get("show")) == "false" for entry in tooltip_entries(visual)]
    if is_scatter(visual) and not (off and all(off)):
        return [f"{where} shows a tooltip; a layer outside the 21 shows none"]
    return []


def scatter_problems(page: str, visual: dict) -> list[str]:
    """Mechanism 1 and 2: each scatter layer draws every point unsampled and keeps its plot area
    fixed to the image behind it."""
    where = label(page, visual)
    problems = []
    if point_limit(visual) < MIN_POINT_LIMIT:
        problems.append(
            f"{where}: dataVolume {point_limit(visual)}, under {MIN_POINT_LIMIT}"
        )
    options = visual["visual"].get("query", {}).get("options", {})
    if options.get("allowOverlappingPointsSample") is not False:
        problems.append(f"{where}: high-density sampling is not off")
    if literal(first_properties(visual, "general").get("responsive")) != "false":
        problems.append(f"{where}: responsive is not false")
    if literal(first_properties(visual, "bubbles").get("preventOverflow")) != "false":
        problems.append(f"{where}: Auto-fit markers (preventOverflow) is not false")
    return problems


def point_count_problems(
    placed: list[tuple[str, dict]], entries: list[dict], exported: dict
) -> list[str]:
    """Each scatter layer is named by a registry entry, as its visual or in its layers list, whose
    export gives the points the layer draws in a column named points, at most its dataVolume,
    beside its plotted rows and distinct Details values, all three the same number."""
    problems = []
    for page, visual in placed:
        if not is_scatter(visual):
            continue
        where = f"{page}/{visual['name']}"
        counted = [
            entry
            for entry in entries
            if where == entry.get("visual") or where in entry.get("layers", [])
        ]
        rows = [row for entry in counted for row in exported.get(entry["id"], [])]
        rows = [row for row in rows if POINTS in row]
        if not rows:
            problems.append(
                f"{label(page, visual)}: no registered export counts its {POINTS}"
            )
            continue
        points = max(row[POINTS] for row in rows)
        if points > point_limit(visual):
            problems.append(
                f"{label(page, visual)}: {points} points over its limit of "
                f"{point_limit(visual)}"
            )
        for row in rows:
            tied = (row.get(PLOTTED_ROWS), row.get(DISTINCT_DETAILS), row[POINTS])
            if len(set(tied)) != 1:
                problems.append(
                    f"{label(page, visual)}: {tied[0]} plotted rows, {tied[1]} distinct "
                    f"Details values and {tied[2]} points; each must be the same"
                )
    return problems


def report_page(name: str) -> tuple[dict, list[dict]]:
    [(folder, page)] = [
        (folder, page) for folder, page in pages() if page["displayName"] == name
    ]
    return copy.deepcopy(page), copy.deepcopy(page_visuals(folder))


def visual_on(page_name: str, visual_name: str) -> dict:
    _, placed = report_page(page_name)
    return next(visual for visual in placed if visual["name"] == visual_name)


def census_stack() -> list[dict]:
    names = (
        "c3n5u5s00000000v0001",
        "c3n5u5s00000000v0004",
        "c3n5u5s00000000v0008",
        "c3n5u5s00000000v0007",
        "c3n5u5s00000000v0009",
    )
    return [visual_on("The Census", name) for name in names]


def test_every_visual_on_a_visible_page_keeps_its_layer_order():
    problems = layer_order_problems(page_layers())
    assert not problems, "\n".join(problems)


def test_layer_order_rule_fails_a_visual_that_jumps_in_front():
    layer = visual_on("The Census", "c3n5u5s00000000v0004")
    assert layer_order_problems([("planted", layer)]) == []
    jumping = copy.deepcopy(layer)
    general = jumping["visual"]["visualContainerObjects"]["general"][0]["properties"]
    general["keepLayerOrder"] = {"expr": {"Literal": {"Value": "false"}}}
    assert layer_order_problems([("planted", jumping)]) == [
        f"planted/{jumping['name']} (scatterChart) does not keep its layer order"
    ]


def test_every_stack_runs_from_its_ghost_to_its_ring_with_a_click_target_on_top():
    problems = [
        problem
        for folder, page in visible_pages()
        for layers in stacks(page_visuals(folder))
        for problem in stack_problems(page["name"], layers)
    ]
    assert not problems, "\n".join(problems)


def test_stack_rule_fails_a_ghost_on_top_and_a_ring_over_the_click_target():
    layers = census_stack()
    assert [layer_role(layer, CENSUS_PAGE) for layer in layers] == [
        "ghost",
        "plotted",
        "21",
        "ring",
        "hit",
    ]
    assert stack_problems(CENSUS_PAGE, layers) == []
    without_hit = copy.deepcopy(layers)[:-1]
    ghost, plotted, the_21, ring, hit = layers
    ghost["position"]["z"] = 6000
    assert stack_problems(CENSUS_PAGE, stacks(layers)[0]) == [
        f"{CENSUS_PAGE}: the ghost layer {ghost['name']} (z 6000) is drawn over the {role} layer "
        f"{other['name']} (z {other['position']['z']})"
        for role, other in (("plotted", plotted), ("21", the_21), ("ring", ring))
    ] + [
        f"{CENSUS_PAGE}: {label(CENSUS_PAGE, ghost)} and {label(CENSUS_PAGE, hit)} share z 6000"
    ]
    assert stack_problems(CENSUS_PAGE, without_hit) == [
        (
            f"{CENSUS_PAGE}: the top layer {ring['name']} is the ring layer, which takes every "
            "click and hover in the box; a plotted or hit layer goes on top"
        )
    ]


def test_every_ghost_keeps_its_points_whatever_is_clicked():
    related = related_tables()
    problems = [
        problem
        for folder, page in visible_pages()
        for problem in ghost_problems(
            page["name"],
            page_visuals(folder),
            page.get("visualInteractions", []),
            related,
        )
    ]
    assert not problems, "\n".join(problems)


def test_ghost_rule_fails_a_data_filter_onto_the_ghost():
    page, placed = report_page("The Census")
    page_id = page["name"]
    interactions = page["visualInteractions"]
    related = related_tables()
    assert "Arrangement" not in related
    assert ghost_problems(page_id, placed, interactions, related) == []
    ghost = next(v for v in placed if v["name"] == "c3n5u5s00000000v0001")
    plotted = next(v for v in placed if v["name"] == "c3n5u5s00000000v0004")
    planted = [
        {**entry, "type": "DataFilter"}
        if (entry["source"], entry["target"]) == (plotted["name"], ghost["name"])
        else entry
        for entry in interactions
    ]
    assert ghost_problems(page_id, placed, planted, related) == [
        (
            f"{page_id}/{plotted['name']} (scatterChart) -> ghost {ghost['name']}: DataFilter, "
            "not NoFilter"
        )
    ]
    dropped = [entry for entry in interactions if entry["source"] != plotted["name"]]
    assert ghost_problems(page_id, placed, dropped, related) == [
        (
            f"{page_id}/{plotted['name']} (scatterChart) -> ghost {ghost['name']}: the default "
            "filter, not NoFilter"
        )
    ]


def test_every_drawn_layer_meets_three_to_one_on_white():
    problems = [
        problem
        for page, visual in page_layers()
        if is_scatter(visual)
        for problem in mark_problems(page, visual)
    ]
    assert not problems, "\n".join(problems)


def test_mark_rule_fails_a_faded_mark():
    plotted = visual_on("The Census", "c3n5u5s00000000v0004")
    plotted["visual"]["objects"]["markers"][0]["properties"]["transparency"] = {
        "expr": {"Literal": {"Value": "15D"}}
    }
    assert mark_problems("p", plotted) == [
        (
            f"p/{plotted['name']} (scatterChart): its fill takes a measure's colour drawn "
            "15% transparent, not opaque"
        )
    ]
    dots = visual_on("The method", "3e57c1c1e5000000a001")
    dots["visual"]["objects"]["dataPoint"][0]["properties"]["defaultColor"]["solid"][
        "color"
    ] = {"expr": {"Literal": {"Value": "'#949494'"}}}
    assert mark_problems("p", dots) == [
        (
            f"p/{dots['name']} (scatterChart): fill #949494 at 0% draws as #949494 "
            "2.78:1, under 3.0:1 on paper"
        )
    ]
    dots["visual"]["objects"]["markers"][0]["properties"]["transparency"] = {
        "expr": {"Literal": {"Value": "15D"}}
    }
    assert mark_problems("p", dots) == [
        (
            f"p/{dots['name']} (scatterChart): fill #949494 at 15% draws as #A4A4A4 "
            "2.49:1, under 3.0:1 on white"
        ),
        (
            f"p/{dots['name']} (scatterChart): fill #949494 at 15% draws as #A3A3A3 "
            "2.31:1, under 3.0:1 on paper"
        ),
    ]


def test_mark_rule_fails_faded_marks_on_dark_ground_ring_and_outside_leaders():
    leaders = visual_on("The method", "3e57c1c1e5000000a001")
    leaders["name"] = "c3n5u5s00000000v0002"
    leaders["visual"]["objects"]["dataPoint"][0]["properties"]["defaultColor"]["solid"][
        "color"
    ] = {"expr": {"Literal": {"Value": "'#949494'"}}}
    assert mark_problems(CENSUS_PAGE, leaders) == [
        (
            f"{CENSUS_PAGE}/c3n5u5s00000000v0002 (scatterChart): fill #949494 at 0% "
            "draws as #949494 2.78:1, under 3.0:1 on paper"
        )
    ]
    dark_faded = visual_on("The method", "3e57c1c1e5000000a001")
    dark_faded["name"] = "c3n5u5s00000000v0007"
    dark_faded["visual"]["objects"]["dataPoint"][0]["properties"]["defaultColor"][
        "solid"
    ]["color"] = {"expr": {"Literal": {"Value": "'#949494'"}}}
    dark_faded["visual"]["objects"]["markers"][0]["properties"]["transparency"] = {
        "expr": {"Literal": {"Value": "65D"}}
    }
    assert mark_problems(CENSUS_PAGE, dark_faded) == [
        (
            f"{CENSUS_PAGE}/c3n5u5s00000000v0007 (scatterChart): fill #949494 at 65% "
            "draws as #3F3F3F 1.79:1, under 3.0:1 on ink"
        ),
        (
            f"{CENSUS_PAGE}/c3n5u5s00000000v0007 (scatterChart): fill #949494 at 65% "
            "draws as #528565 1.18:1, under 3.0:1 on ring"
        ),
    ]
    ring_faint = visual_on("The method", "3e57c1c1e5000000a001")
    ring_faint["name"] = "c3n5u5s00000000v0005"
    ring_faint["visual"]["objects"]["dataPoint"][0]["properties"]["defaultColor"][
        "solid"
    ]["color"] = {"expr": {"Literal": {"Value": "'#949494'"}}}
    assert mark_problems(CENSUS_PAGE, ring_faint) == [
        (
            f"{CENSUS_PAGE}/c3n5u5s00000000v0005 (scatterChart): fill #949494 at 0% "
            "draws as #949494 1.67:1, under 3.0:1 on ring"
        )
    ]


def test_every_scatter_layer_draws_unsampled_on_a_fixed_plot_area():
    problems = [
        problem
        for page, visual in page_layers()
        if is_scatter(visual)
        for problem in scatter_problems(page, visual)
        + details_problems(page, visual)
        + fit_problems(page, visual)
    ]
    assert not problems, "\n".join(problems)


def test_scatter_rule_fails_a_low_limit_sampling_and_a_responsive_plot():
    layer = visual_on("The Census", "c3n5u5s00000000v0001")
    general = layer["visual"]["objects"]["general"][0]["properties"]
    general["dataVolume"] = {"expr": {"Literal": {"Value": "3500L"}}}
    general["responsive"] = {"expr": {"Literal": {"Value": "true"}}}
    layer["visual"]["query"]["options"]["allowOverlappingPointsSample"] = True
    where = f"planted/{layer['name']} (scatterChart)"
    assert scatter_problems("planted", layer) == [
        f"{where}: dataVolume 3500, under {MIN_POINT_LIMIT}",
        f"{where}: high-density sampling is not off",
        f"{where}: responsive is not false",
    ]


def test_details_rule_fails_a_layer_whose_category_moved_to_the_legend():
    layer = visual_on("The Census", "c3n5u5s00000000v0004")
    state = layer["visual"]["query"]["queryState"]
    state["Series"] = state.pop("Category")
    where = f"p/{layer['name']} (scatterChart)"
    assert details_problems("p", layer) == [
        f"{where}: 0 Details fields, not one",
        f"{where}: a Legend (Series) field splits its points",
    ]


def test_fit_rule_fails_a_plot_area_image_set_to_fill():
    layer = visual_on("The Census", "c3n5u5s00000000v0001")
    assert fit_problems("p", layer) == []
    layer["visual"]["objects"]["plotArea"][0]["properties"]["fit"] = {
        "expr": {"Literal": {"Value": "'Fill'"}}
    }
    assert fit_problems("p", layer) == [
        f"p/{layer['name']} (scatterChart): its plot-area image fits 'Fill', not 'Stretch'"
    ]


def test_the_planet_card_opens_only_over_the_21_or_with_the_short_card():
    section = card_section()
    exported = json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"]
    short_cards = exported.get(SHORT_CARD, [])
    problems = [
        problem
        for page, visual in page_layers()
        for problem in card_problems(page, visual, section, short_cards)
    ]
    if any(
        opens(visual, section) and layer_role(visual) == "hit"
        for _, visual in page_layers()
    ):
        problems += short_card_text_problems(*card_page())
    assert not problems, "\n".join(problems)


def test_card_rule_fails_the_card_on_every_planet_and_a_ghost_with_a_tooltip():
    section = card_section()
    the_21 = visual_on("The Shortlist", "22a00000000000000010")
    assert opens(the_21, section) and card_problems("p", the_21, section) == []
    everyone = copy.deepcopy(the_21)
    category = everyone["visual"]["query"]["queryState"]["Category"]["projections"][0]
    category["field"]["Column"]["Expression"]["SourceRef"]["Entity"] = "FactPlanet"
    assert card_problems("p", everyone, section) == [
        (
            f"p/{everyone['name']} (scatterChart) opens the Planet card, but its rows are "
            "not limited to the 21"
        )
    ]
    ghost = visual_on("The Census", "c3n5u5s00000000v0001")
    assert card_problems("p", ghost, section) == []
    del ghost["visual"]["visualContainerObjects"]["visualTooltip"]
    assert card_problems("p", ghost, section) == [
        (
            f"p/{ghost['name']} (scatterChart) shows a tooltip; a layer outside the 21 "
            "shows none"
        )
    ]


def test_card_rule_fails_a_hit_layer_whose_card_falls_back_to_seat_1():
    section = card_section()
    hit = visual_on("The Census", "c3n5u5s00000000v0009")
    assert opens(hit, section) and layer_role(hit) == "hit" and not limited_to_21(hit)
    short = {"outside": 5769, "own_name": 5769, "short": 5769, "seat_1": 0}
    assert card_problems("p", hit, section, [short]) == []
    where = f"p/{hit['name']} (scatterChart) opens the Planet card over planets outside the 21"
    fallback = {**short, "own_name": 5766, "seat_1": 3}
    assert card_problems("p", hit, section, [fallback]) == [
        f"{where}, but 3 of 5769 cards outside the 21 name another planet",
        f"{where}, but 3 of 5769 cards outside the 21 fall back to seat 1",
    ]
    assert card_problems("p", hit, section) == [
        f"{where}, but no {SHORT_CARD} export shows the card for planets outside the 21"
    ]


def test_short_card_rule_fails_headers_a_rule_a_static_run_and_a_fixed_shape():
    page, visuals = card_page()
    assert short_card_text_problems(page, visuals) == []
    planted = copy.deepcopy(visuals)
    table = next(v for v in planted if v["visual"]["visualType"] == "tableEx")
    header = table["visual"]["objects"]["columnHeaders"][0]["properties"]
    ink = {"solid": {"color": {"expr": {"Literal": {"Value": "'#111111'"}}}}}
    header["fontColor"] = ink
    header["outlineColor"] = ink
    textbox = next(v for v in planted if v["visual"]["visualType"] == "textbox")
    general = textbox["visual"]["objects"]["general"][0]["properties"]
    general["paragraphs"][0]["textRuns"].append(
        {"value": "Size × Earth", "textStyle": {}}
    )
    shape = next(v for v in planted if v["visual"]["visualType"] == "shape")
    shape["visual"]["objects"]["fill"][0]["properties"]["fillColor"] = ink
    assert sorted(short_card_text_problems(page, planted)) == sorted(
        [
            f"{label(page, table)} draws its column headers on the short card",
            f"{label(page, table)} draws a rule under its headers on the short card",
            f"{label(page, textbox)} draws 'Size × Earth' on the short card",
            f"{label(page, shape)} draws a fixed shape on the short card",
        ]
    )
    short = {"outside": 6449, "own_name": 6449, "short": 6449, "seat_1": 0}
    assert short_card_problems([{**short, "short": 6448}]) == [
        "1 of 6449 cards outside the 21 are not the short card"
    ]


def test_every_scatter_layer_has_a_registered_point_count_under_its_limit():
    exported = json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"]
    problems = point_count_problems(page_layers(), registry_entries(), exported)
    assert not problems, "\n".join(problems)


def counted(points: int) -> dict:
    return {POINTS: points, PLOTTED_ROWS: points, DISTINCT_DETAILS: points}


def test_point_count_rule_fails_an_uncounted_layer_one_over_its_limit_and_a_split():
    ghost = visual_on("The Census", "c3n5u5s00000000v0001")
    plotted = visual_on("The Census", "c3n5u5s00000000v0004")
    placed = [("p", ghost), ("p", plotted)]
    entries = [
        {"id": "counts", "visual": None, "layers": [f"p/{ghost['name']}"]},
        {"id": "plotted", "visual": f"p/{plotted['name']}"},
    ]
    exported = {"counts": [counted(5790)], "plotted": [counted(6470)]}
    assert point_count_problems(placed, entries, exported) == []
    over = exported | {"plotted": [counted(12000)]}
    assert point_count_problems(placed, entries, over) == [
        f"p/{plotted['name']} (scatterChart): 12000 points over its limit of 10000"
    ]
    assert point_count_problems(placed, entries[1:], exported) == [
        f"p/{ghost['name']} (scatterChart): no registered export counts its points"
    ]
    split = exported | {"plotted": [counted(6470) | {DISTINCT_DETAILS: 6067}]}
    assert point_count_problems(placed, entries, split) == [
        (
            f"p/{plotted['name']} (scatterChart): 6470 plotted rows, 6067 distinct Details "
            "values and 6470 points; each must be the same"
        )
    ]
