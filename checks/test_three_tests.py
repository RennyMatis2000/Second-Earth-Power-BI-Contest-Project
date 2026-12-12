import copy
import json
import math
import re

import numpy as np
import pytest
from PIL import Image
from recount_three_tests import (
    three_tests_matrix_alt,
    three_tests_sensitivity,
    three_tests_zone_strip,
    three_tests_zone_strip_alt,
)
from test_layers import ranked_only
from test_report_lint import (
    MODEL_TABLES,
    PAGES,
    RESOURCES,
    TMDL_MEASURE,
    alt_measure,
    bound_fields,
    literal,
    page_set,
    page_visuals,
    placed_visuals,
    tmdl_name,
    tooltip_problems,
)
from write_results import DAX_RESULTS

PAGE = "e2a0t3h7t5s0000p0003"
CENSUS = "e2a0c3n5u5s0000p0001"
SCATTER = "3e57c1c1e5000000a001"
MATRIX = "3e57c1c1e5000000a014"
MATRIX_CARD = "3e57c1c1e5000000c010"
ZONE_STRIP = "3e57c1c1e5000000a019"
ZONE_STRIP_CARD = "3e57c1c1e5000000c011"
ZONE_STRIP_Y = (
    "Zone Strip Inside",
    "Zone Strip Crossing",
    "Zone Strip Point",
    "Zone Strip Unknown Anchor",
)
ZONE_STRIP_TITLE = "'Starlight ranges across the habitable zone'"
ZONE_STRIP_ALT = "Alt Zone Strip"
ZONE_STRIP_LINES = {
    "'Hot edge'": ("Zone Strip Hot Edge", "'left'"),
    "'Earth'": ("Zone Strip Earth", "'right'"),
    "'Mars'": ("Zone Strip Mars", "'left'"),
    "'Cold edge'": ("Zone Strip Cold Edge", "'right'"),
}
ZONE_STRIP_CARD_GAP_PX = 12
CARD_ROUTES = ("3e57c1c1e5000000a003", "3e57c1c1e5000000a006")
SEAT_LABEL = "3e57c1c1e5000000a017"
SEAT_ROUTE = "3e57c1c1e5000000a018"
SEAT_MEASURE = "Three Tests Seat Route"
ROUTE_TOOLTIP = "'Ctrl+click in Power BI Desktop'"
PLOT_TOP_PX = 8
VALUE_INSET_PX = 1
GEOMETRY_PX = 0.5
BAND_REACH_PX = 5
OUTLIER_PX = 1
RAYS = 1440
RAY_STEP_PX = 0.25
NEUTRAL_SPREAD = 24
BLUE = "#2A33EA"
BLUE_FORMS = (BLUE.lower(), "%23" + BLUE[1:].lower())
MEASURE_REFERENCE = re.compile(r"\[([^\]]+)\]")
CARD_PADDING_PX = 16
TOP_PICKS_ORDER = [
    "Kepler-1649 c",
    "TRAPPIST-1 e",
    "Kepler-1229 b",
    "TOI-700 d",
    "Kepler-62 f",
    "GJ 3378 b",
]


def visual(name: str) -> dict:
    path = PAGES / PAGE / "visuals" / name / "visual.json"
    return json.loads(path.read_text(encoding="utf-8"))


def page_json() -> dict:
    return json.loads((PAGES / PAGE / "page.json").read_text(encoding="utf-8"))


def exported(query_id: str) -> list[dict]:
    return json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"][query_id]


def axis(objects: dict, name: str) -> tuple[float, float]:
    found = objects[name][0]["properties"]
    return tuple(float(literal(found[end]).rstrip("D")) for end in ("start", "end"))


def plot_image(container: dict) -> Image.Image:
    plot = container["visual"]["objects"]["plotArea"][0]["properties"]["image"]
    item = plot["image"]["url"]["expr"]["ResourcePackageItem"]["ItemName"]
    return Image.open(RESOURCES / item).convert("RGBA")


def fitted_circle(u: np.ndarray, v: np.ndarray, weight: np.ndarray) -> tuple:
    """The least-squares circle through weighted points: centre (u, v) and radius."""
    rows = np.column_stack([u, v, np.ones_like(u)]) * np.sqrt(weight)[:, None]
    rhs = (u * u + v * v) * np.sqrt(weight)
    a, b, c = np.linalg.lstsq(rows, rhs, rcond=None)[0]
    cu, cv = a / 2, b / 2
    return cu, cv, math.sqrt(c + cu * cu + cv * cv)


def ink_weight(image: Image.Image) -> np.ndarray:
    """How much dark, neutral ink each pixel holds, 0 to 1; the green lens fill holds none."""
    rgba = np.asarray(image, float)
    rgb, alpha = rgba[..., :3], rgba[..., 3] / 255
    neutral = (rgb.max(2) - rgb.min(2)) < NEUTRAL_SPREAD
    return np.where(neutral, (255 - rgb.mean(2)) / 255 * alpha, 0)


def ring_points(ink: np.ndarray, circle: tuple) -> tuple[np.ndarray, np.ndarray]:
    """Where the ink band's centre lies on each of RAYS rays out from the expected centre."""
    cu, cv, r = circle
    angles = np.linspace(0, 2 * np.pi, RAYS, endpoint=False)
    steps = np.arange(-BAND_REACH_PX, BAND_REACH_PX + RAY_STEP_PX, RAY_STEP_PX)
    radii = r + steps[None, :]
    us = cu + radii * np.cos(angles)[:, None]
    vs = cv + radii * np.sin(angles)[:, None]
    iu = np.clip(np.floor(us).astype(int), 0, ink.shape[1] - 1)
    iv = np.clip(np.floor(vs).astype(int), 0, ink.shape[0] - 1)
    weight = ink[iv, iu]
    total = weight.sum(1)
    inked = total > 0
    centre = (weight * radii).sum(1)[inked] / total[inked]
    return (
        cu + centre * np.cos(angles[inked]),
        cv + centre * np.sin(angles[inked]),
    )


def drawn_circles(image: Image.Image, expected: list[tuple]) -> list[tuple]:
    """Each circle's centre and radius as the image draws it."""
    ink = ink_weight(image)
    found = []
    for circle in expected:
        u, v = ring_points(ink, circle)
        ones = np.ones_like(u)
        fit = fitted_circle(u, v, ones)
        kept = np.abs(np.hypot(u - fit[0], v - fit[1]) - fit[2]) < OUTLIER_PX
        found.append(fitted_circle(u[kept], v[kept], ones[kept]))
    return found


def image_range(container: dict) -> tuple[tuple, tuple]:
    """The chart units the plot-area image spans."""
    objects = container["visual"]["objects"]
    (x0, x1), (y0, y1) = axis(objects, "categoryAxis"), axis(objects, "valueAxis")
    return (x0, x1), (y0 - VALUE_INSET_PX, y1 + VALUE_INSET_PX)


def expected_circles(container: dict, image: Image.Image) -> list[tuple]:
    (x0, x1), (y0, y1) = image_range(container)
    across, up = image.width / (x1 - x0), image.height / (y1 - y0)
    return [
        (
            (row["centre_x"] - x0) * across,
            (y1 - row["centre_y"]) * up,
            row["radius"] * across,
        )
        for row in exported("three-tests-circles")
    ]


def test_the_plot_image_draws_each_circle_where_circle_outline_puts_it():
    container = visual(SCATTER)
    image = plot_image(container)
    expected = expected_circles(container, image)
    far = [
        (row["circle"], drawn, wanted)
        for row, drawn, wanted in zip(
            exported("three-tests-circles"),
            drawn_circles(image, expected),
            expected,
        )
        if max(abs(a - b) for a, b in zip(drawn, wanted)) > GEOMETRY_PX
    ]
    assert not far, (
        f"circles drawn more than {GEOMETRY_PX} px from CircleOutline's centre or radius "
        f"(drawn u, v, r against exported): {far}"
    )


def test_circle_fit_finds_a_planted_shift():
    container = visual(SCATTER)
    image = plot_image(container)
    expected = expected_circles(container, image)
    moved = Image.new("RGBA", image.size, (0, 0, 0, 0))
    moved.paste(image, (2, 0))
    star = drawn_circles(moved, expected[:1])[0]
    assert abs(star[0] - expected[0][0] - 2) < GEOMETRY_PX


def test_one_chart_unit_is_one_pixel_both_ways_on_the_plot_and_its_image():
    container = visual(SCATTER)
    objects = container["visual"]["objects"]
    (x0, x1), (y0, y1) = image_range(container)
    image = plot_image(container)
    box = container["position"]
    fit = literal(objects["plotArea"][0]["properties"]["fit"])
    assert fit == "'Stretch'"
    assert (image.width, image.height) == (x1 - x0, y1 - y0)
    assert (box["width"], box["height"] - PLOT_TOP_PX) == (x1 - x0, y1 - y0)


def planet_card_tooltip_problems(
    placed: dict[str, dict], found: dict[str, dict]
) -> list[str]:
    targets = {f"{PAGE}/{MATRIX}": "Planet card"}
    problems = tooltip_problems(placed, found, targets)
    card = next(
        name for name, page in found.items() if page["displayName"] == "Planet card"
    )
    others = [
        where
        for where, container in placed.items()
        if where.startswith(f"{PAGE}/") and where not in targets
        for entry in container["visual"]
        .get("visualContainerObjects", {})
        .get("visualTooltip", [])
        if literal(entry.get("properties", {}).get("section")) == f"'{card}'"
    ]
    if others:
        problems.append(
            f"the Planet card opens outside the sensitivity matrix: {others}"
        )
    return problems


def test_only_the_sensitivity_matrix_carries_the_planet_card():
    _, found = page_set()
    problems = planet_card_tooltip_problems(placed_visuals(), found)
    assert not problems, "\n".join(problems)


def test_planet_card_rule_fails_when_the_matrix_tooltip_is_off_or_elsewhere():
    _, found = page_set()
    placed = copy.deepcopy(placed_visuals())
    where = f"{PAGE}/{MATRIX}"
    placed[where]["visual"]["visualContainerObjects"]["visualTooltip"][0]["properties"][
        "show"
    ] = {"expr": {"Literal": {"Value": "false"}}}
    assert planet_card_tooltip_problems(placed, found)
    placed = copy.deepcopy(placed_visuals())
    placed[f"{PAGE}/{SCATTER}"]["visual"]["visualContainerObjects"]["visualTooltip"] = (
        copy.deepcopy(
            placed[where]["visual"]["visualContainerObjects"]["visualTooltip"]
        )
    )
    assert any(
        "opens outside the sensitivity matrix" in problem
        for problem in planet_card_tooltip_problems(placed, found)
    )


def has_top_pick_filter(container: dict) -> bool:
    for entry in container.get("filterConfig", {}).get("filters", []):
        measure = entry.get("field", {}).get("Measure", {})
        entity = measure.get("Expression", {}).get("SourceRef", {}).get("Entity")
        if (entity, measure.get("Property")) != ("_Measures", "Top Pick"):
            continue
        for clause in entry.get("filter", {}).get("Where", []):
            comp = clause.get("Condition", {}).get("Comparison", {})
            if (
                comp.get("ComparisonKind") == 0
                and comp.get("Right", {}).get("Literal", {}).get("Value") == "1L"
            ):
                return True
    return False


def matrix_problems(container: dict) -> list[str]:
    """Verify the sensitivity matrix pivotTable's fields, sort, filters, colour and headings."""
    problems = []
    vis = container["visual"]
    if vis.get("visualType") != "pivotTable":
        problems.append(f"visualType is {vis.get('visualType')}, not pivotTable")
    state = vis.get("query", {}).get("queryState", {})
    expected_roles = {
        "Rows": ("Column", "FactPlanet", "PlanetName"),
        "Columns": ("Column", "Definitions", "Header"),
        "Values": ("Measure", "_Measures", "Rank Under Definition"),
    }
    for role, (kind, entity, prop) in expected_roles.items():
        projs = state.get(role, {}).get("projections", [])
        fields = [
            (
                p["field"][kind]["Expression"]["SourceRef"]["Entity"],
                p["field"][kind]["Property"],
            )
            for p in projs
            if kind in p.get("field", {})
        ]
        if fields != [(entity, prop)]:
            problems.append(f"{role} projections are {fields}, not {[(entity, prop)]}")
    sorts = vis.get("query", {}).get("sortDefinition", {}).get("sort", [])
    if not any(
        s.get("direction") == "Ascending"
        and s.get("field", {}).get("Measure", {}).get("Property")
        == "Rank Under Definition"
        for s in sorts
    ):
        problems.append("matrix is not sorted Ascending by Rank Under Definition")
    if not ranked_only(container):
        problems.append(
            "matrix is missing FactPlanet[ShortlistRank] is not null filter"
        )
    if not has_top_pick_filter(container):
        problems.append("matrix is missing _Measures[Top Pick] = 1L filter")
    values = vis.get("objects", {}).get("values", [])
    colour_bound = any(
        entry.get("selector", {}).get("metadata") == "_Measures.Rank Under Definition"
        and entry.get("properties", {})
        .get("fontColor", {})
        .get("solid", {})
        .get("color", {})
        .get("expr", {})
        .get("Measure", {})
        .get("Property")
        == "Rank Matrix Colour"
        for entry in values
    )
    if not colour_bound:
        problems.append(
            "matrix values lack conditional fontColor bound to Rank Matrix Colour"
        )
    subtotals = vis.get("objects", {}).get("subTotals", [{}])[0].get("properties", {})
    if (
        literal(subtotals.get("rowSubtotals")) != "false"
        or literal(subtotals.get("columnSubtotals")) != "false"
    ):
        problems.append("matrix subtotals must both be false")
    containers = vis.get("visualContainerObjects", {})
    title_props = containers.get("title", [{}])[0].get("properties", {})
    if (
        literal(title_props.get("show")) != "true"
        or literal(title_props.get("text")) != "'Top picks across five rankings'"
    ):
        problems.append("matrix title must show 'Top picks across five rankings'")
    sub_props = containers.get("subTitle", [{}])[0].get("properties", {})
    if literal(sub_props.get("show")) != "false":
        problems.append("matrix subTitle must be off")
    if alt_measure(container) != "Alt Top Picks":
        problems.append(
            f"matrix alt text is {alt_measure(container)}, not Alt Top Picks"
        )
    return problems


def test_sensitivity_matrix_uses_expected_pivot_fields_filters_and_colour():
    problems = matrix_problems(visual(MATRIX))
    assert not problems, "\n".join(problems)


def test_sensitivity_matrix_rule_fails_planted_mutations():
    assert matrix_problems(visual(MATRIX)) == []
    dropped_rank = copy.deepcopy(visual(MATRIX))
    dropped_rank["filterConfig"]["filters"] = dropped_rank["filterConfig"]["filters"][
        1:
    ]
    assert any("ShortlistRank" in p for p in matrix_problems(dropped_rank))
    dropped_pick = copy.deepcopy(visual(MATRIX))
    dropped_pick["filterConfig"]["filters"] = dropped_pick["filterConfig"]["filters"][
        :1
    ]
    assert any("Top Pick" in p for p in matrix_problems(dropped_pick))
    dropped_colour = copy.deepcopy(visual(MATRIX))
    dropped_colour["visual"]["objects"]["values"] = dropped_colour["visual"]["objects"][
        "values"
    ][:1]
    assert any("Rank Matrix Colour" in p for p in matrix_problems(dropped_colour))


def matrix_layout_problems(card: dict, matrix: dict) -> list[str]:
    problems = []
    cx, cy, cw, ch = (card["position"][k] for k in ("x", "y", "width", "height"))
    mx, my, mw, mh = (matrix["position"][k] for k in ("x", "y", "width", "height"))
    pads = (mx - cx, my - cy, (cx + cw) - (mx + mw), (cy + ch) - (my + mh))
    if min(pads) < CARD_PADDING_PX:
        problems.append(f"matrix padding {pads} is under {CARD_PADDING_PX} px")
    widths = {
        entry.get("selector", {}).get("metadata"): float(
            literal(entry.get("properties", {}).get("value")).rstrip("D")
        )
        for entry in matrix["visual"].get("objects", {}).get("columnWidth", [])
        if literal(entry.get("properties", {}).get("value"))
    }
    needed = widths.get("FactPlanet.PlanetName", 0) + 5 * widths.get(
        "_Measures.Rank Under Definition", 0
    )
    if needed <= 0 or needed > mw:
        problems.append(f"column widths sum to {needed} px against {mw} px box")
    return problems


def test_sensitivity_matrix_sits_inside_its_card_with_padding_and_fits_columns():
    problems = matrix_layout_problems(visual(MATRIX_CARD), visual(MATRIX))
    assert not problems, "\n".join(problems)


def test_matrix_layout_rule_fails_cramped_padding_and_wide_columns():
    card, matrix = copy.deepcopy(visual(MATRIX_CARD)), copy.deepcopy(visual(MATRIX))
    assert matrix_layout_problems(card, matrix) == []
    matrix["position"]["x"] = card["position"]["x"] + 8
    assert any("padding" in p for p in matrix_layout_problems(card, matrix))
    matrix = copy.deepcopy(visual(MATRIX))
    matrix["visual"]["objects"]["columnWidth"][1]["properties"]["value"] = {
        "expr": {"Literal": {"Value": "140D"}}
    }
    assert any("column widths" in p for p in matrix_layout_problems(card, matrix))


def matrix_seat_interaction_problems(page: dict) -> list[str]:
    no_filters = {
        (entry["source"], entry["target"])
        for entry in page.get("visualInteractions", [])
        if entry.get("type") == "NoFilter"
    }
    problems = []
    for target in (SEAT_LABEL, SEAT_ROUTE):
        if (MATRIX, target) in no_filters:
            problems.append(f"matrix -> {target} has NoFilter, blocking See its seat")
    for target in (
        "3e57c1c1e5000000a001",
        "3e57c1c1e5000000a002",
        "3e57c1c1e5000000a009",
    ):
        if (MATRIX, target) not in no_filters:
            problems.append(f"matrix -> {target} is missing NoFilter")
    return problems


def test_sensitivity_matrix_filters_see_its_seat_and_leaves_counts_untouched():
    problems = matrix_seat_interaction_problems(page_json())
    assert not problems, "\n".join(problems)


def test_interaction_rule_fails_nofilter_onto_see_its_seat():
    page = copy.deepcopy(page_json())
    assert matrix_seat_interaction_problems(page) == []
    page["visualInteractions"].append(
        {"source": MATRIX, "target": SEAT_ROUTE, "type": "NoFilter"}
    )
    assert any(SEAT_ROUTE in p for p in matrix_seat_interaction_problems(page))


def reference_problems(visuals: list[dict], star_rows: list[dict]) -> list[str]:
    texts = [json.dumps(v) for v in visuals] + [json.dumps(star_rows)]
    joined = "\n".join(texts)
    problems = []
    if "the Sun" not in joined:
        problems.append("The method is missing 'the Sun' reference")
    if "Earth" not in joined:
        problems.append("The method is missing 'Earth' reference")
    return problems


def test_the_method_keeps_both_sun_and_earth_references():
    visuals = page_visuals(PAGES / PAGE)
    problems = reference_problems(visuals, exported("three-tests-star-card"))
    assert not problems, "\n".join(problems)


def test_reference_rule_fails_when_sun_or_earth_is_removed():
    visuals = copy.deepcopy(page_visuals(PAGES / PAGE))
    star_rows = copy.deepcopy(exported("three-tests-star-card"))
    assert reference_problems(visuals, star_rows) == []
    no_sun_rows = [
        {**row, "sun": row["sun"].replace("the Sun", "host star")} for row in star_rows
    ]
    assert reference_problems(visuals, no_sun_rows) == [
        "The method is missing 'the Sun' reference"
    ]
    no_earth_visuals = json.loads(
        json.dumps(visuals).replace("Earth", "reference planet")
    )
    assert reference_problems(no_earth_visuals, star_rows) == [
        "The method is missing 'Earth' reference"
    ]


@pytest.mark.starter
def test_sensitivity_recount_covers_six_top_picks_across_five_rankings():
    rows = three_tests_sensitivity()
    assert len(rows) == 30
    planets = list(dict.fromkeys(row["PlanetName"] for row in rows))
    assert planets == TOP_PICKS_ORDER
    kepler = [row for row in rows if row["PlanetName"] == "Kepler-1649 c"]
    assert [row["rank"] for row in kepler] == [
        "\u25cf 1",
        "\u25cf 1",
        "\u25cf 1",
        "\u25cf 1",
        "2=",
    ]
    assert [row["colour"] for row in kepler] == [
        "#1A8040",
        "#1A8040",
        "#1A8040",
        "#1A8040",
        "#111111",
    ]
    [alt] = three_tests_matrix_alt()
    assert alt["measure"] == "Alt Top Picks"
    assert len(alt["alt_text"]) < 250


def link(name: str) -> dict:
    container = visual(name)["visual"]["visualContainerObjects"]
    [entry] = container["visualLink"]
    return entry["properties"]


def test_the_star_and_zone_cards_route_to_the_census_and_see_its_seat_drills():
    for name in CARD_ROUTES:
        found = link(name)
        assert literal(found["type"]) == "'PageNavigation'"
        assert literal(found["navigationSection"]) == f"'{CENSUS}'"
        assert literal(found["tooltip"]) == ROUTE_TOOLTIP
    seat = link(SEAT_ROUTE)
    assert literal(seat["type"]) == "'Drillthrough'"
    assert seat["drillthroughSection"]["expr"]["Measure"]["Property"] == SEAT_MEASURE
    assert literal(seat["enabledTooltip"]) == ROUTE_TOOLTIP


def test_the_seat_route_opens_only_on_one_of_the_21():
    routes = {
        row["selection"]: row.get("route") for row in exported("three-tests-seat-route")
    }
    assert routes == {
        "a planet outside the 21": None,
        "none": None,
        "rank 1": "The Shortlist",
    }


def measure_texts() -> dict[str, str]:
    """Each model measure's TMDL block, its expression and properties, by measure name."""
    texts: dict[str, str] = {}
    for path in sorted(MODEL_TABLES.glob("*.tmdl")):
        name = None
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if match := TMDL_MEASURE.match(line):
                name = tmdl_name(match[1])
                texts[name] = line
            elif name and (not line.strip() or line.startswith("\t\t")):
                texts[name] += "\n" + line
            else:
                name = None
    return texts


def card_measures(texts: dict[str, str]) -> set[str]:
    """The measures the Planet card's visuals bind, and every measure those refer to."""
    _, found = page_set()
    [folder] = [
        PAGES / name
        for name, page in found.items()
        if page["displayName"] == "Planet card"
    ]
    wanted = {
        name
        for container in page_visuals(folder)
        for _, name in bound_fields(container)
        if name in texts
    }
    reached: set[str] = set()
    while wanted:
        name = wanted.pop()
        reached.add(name)
        wanted |= {
            ref
            for ref in MEASURE_REFERENCE.findall(texts[name])
            if ref in texts and ref not in reached
        }
    return reached


def blue_in(texts: dict[str, str]) -> list[str]:
    return sorted(
        where
        for where, text in texts.items()
        if any(form in text.lower() for form in BLUE_FORMS)
    )


def page_and_card_texts() -> dict[str, str]:
    folder = PAGES / PAGE / "visuals"
    texts = {
        path.parent.name: path.read_text(encoding="utf-8")
        for path in folder.glob("*/visual.json")
    }
    measures = measure_texts()
    texts |= {f"measure {name}": measures[name] for name in card_measures(measures)}
    return texts


def test_nothing_on_the_page_or_the_planet_card_it_opens_draws_in_blue():
    texts = page_and_card_texts()
    assert any(key.startswith("measure ") for key in texts)
    blue = blue_in(texts)
    assert not blue, f"blue {BLUE} on The method or its Planet card: {blue}"


def test_blue_rule_fails_a_card_measure_drawing_blue_in_an_svg():
    texts = page_and_card_texts()
    measure = next(key for key in texts if key.startswith("measure "))
    planted = texts | {measure: texts[measure] + " & \"fill='%232a33ea'\""}
    assert blue_in(planted) == [measure]


def field_ref(node: dict) -> tuple[str, str | None, str | None] | None:
    """Extract (kind, entity, property) from a query projection or sort field."""
    for kind in ("Column", "Measure"):
        if kind in node:
            entity = node[kind].get("Expression", {}).get("SourceRef", {}).get("Entity")
            return kind, entity, node[kind].get("Property")
    return None


def measure_ref(prop: dict | None) -> tuple[str | None, str | None]:
    """Extract (entity, property) from a measure-bound formatting property."""
    if not isinstance(prop, dict):
        return None, None
    measure = prop.get("expr", {}).get("Measure", {})
    entity = measure.get("Expression", {}).get("SourceRef", {}).get("Entity")
    return entity, measure.get("Property")


def object_props(entries: list[dict]) -> dict:
    """Merge non-series object entries in order."""
    props: dict = {}
    for entry in entries:
        if "metadata" not in entry.get("selector", {}):
            props.update(entry.get("properties", {}))
    return props


def series_props(entries: list[dict], metadata: str) -> dict:
    """Merge default object properties with those matching a series metadata selector."""
    props = object_props(entries)
    for entry in entries:
        if entry.get("selector", {}).get("metadata") == metadata:
            props.update(entry.get("properties", {}))
    return props


def zone_strip_query_problems(vis: dict, container: dict) -> list[str]:
    """Verify the zone strip chart type, query roles, sort, filters, transparency and dynamic label."""
    problems = []
    if vis.get("visualType") != "clusteredBarChart":
        problems.append(f"visualType is {vis.get('visualType')}, not clusteredBarChart")
    state = vis.get("query", {}).get("queryState", {})
    category = [
        field_ref(p.get("field", {}))
        for p in state.get("Category", {}).get("projections", [])
    ]
    if category != [("Column", "FactPlanet", "PlanetName")]:
        problems.append(
            f"Category projections are {category}, not [('Column', 'FactPlanet', 'PlanetName')]"
        )
    expected_y = [("Measure", "_ThreeTests", name) for name in ZONE_STRIP_Y]
    y_projections = state.get("Y", {}).get("projections", [])
    y_fields = [field_ref(p.get("field", {})) for p in y_projections]
    if y_fields != expected_y:
        problems.append(f"Y projections are {y_fields}, not {expected_y}")
    unknown_display = next(
        (
            p.get("displayName")
            for p in y_projections
            if field_ref(p.get("field", {}))
            == ("Measure", "_ThreeTests", "Zone Strip Unknown Anchor")
        ),
        None,
    )
    if unknown_display != "Error given as 0":
        problems.append(
            "Zone Strip Unknown Anchor displayName is "
            f"{unknown_display!r}, not 'Error given as 0'"
        )
    tooltips = [
        field_ref(p.get("field", {}))
        for p in state.get("Tooltips", {}).get("projections", [])
    ]
    if tooltips != [("Measure", "_ThreeTests", "Zone Strip Order")]:
        problems.append(
            f"Tooltips projections are {tooltips}, not [('Measure', '_ThreeTests', 'Zone Strip Order')]"
        )
    sorts = vis.get("query", {}).get("sortDefinition", {}).get("sort", [])
    if not any(
        s.get("direction") == "Ascending"
        and field_ref(s.get("field", {}))
        == ("Measure", "_ThreeTests", "Zone Strip Order")
        for s in sorts
    ):
        problems.append(
            "zone strip is not sorted Ascending by _ThreeTests[Zone Strip Order]"
        )
    if not ranked_only(container):
        problems.append(
            "zone strip is missing FactPlanet[ShortlistRank] is not null filter"
        )
    if not has_top_pick_filter(container):
        problems.append("zone strip is missing _Measures[Top Pick] = 1L filter")
    objects = vis.get("objects", {})
    data_points = objects.get("dataPoint", [])
    default_trans = literal(object_props(data_points).get("fillTransparency"))
    series_trans = {
        entry.get("selector", {}).get("metadata"): literal(
            entry.get("properties", {}).get("fillTransparency")
        )
        for entry in data_points
        if "metadata" in entry.get("selector", {})
        and "fillTransparency" in entry.get("properties", {})
    }
    expected_series = {f"_ThreeTests.{name}" for name in ZONE_STRIP_Y}
    if default_trans == "100D":
        overridden = {k: v for k, v in series_trans.items() if v != "100D"}
        if overridden:
            problems.append(
                f"zone strip dataPoint fillTransparency overridden: {overridden}"
            )
    elif not (
        expected_series <= series_trans.keys()
        and all(series_trans[s] == "100D" for s in expected_series)
    ):
        problems.append("zone strip dataPoint fillTransparency is not 100D")
    layout = object_props(objects.get("layout", []))
    if literal(layout.get("clusteredGapOverlaps")) != "true":
        problems.append(
            "zone strip layout clusteredGapOverlaps is "
            f"{literal(layout.get('clusteredGapOverlaps'))}, not true"
        )
    if literal(layout.get("clusteredGapSize")) != "100L":
        problems.append(
            "zone strip layout clusteredGapSize is "
            f"{literal(layout.get('clusteredGapSize'))}, not 100L"
        )
    labels = objects.get("labels", [])
    if literal(object_props(labels).get("show")) != "true":
        problems.append("zone strip data labels are not shown")
    anchor_labels: dict = {}
    for entry in labels:
        if (
            entry.get("selector", {}).get("metadata")
            == "_ThreeTests.Zone Strip Unknown Anchor"
        ):
            anchor_labels.update(entry.get("properties", {}))
    if literal(anchor_labels.get("showSeries")) == "false":
        problems.append("Zone Strip Unknown Anchor label showSeries is false")
    if literal(anchor_labels.get("showDynamicLabels")) != "true":
        problems.append("Zone Strip Unknown Anchor showDynamicLabels is not true")
    if measure_ref(anchor_labels.get("dynamicLabelValue")) != (
        "_ThreeTests",
        "Zone Strip Unknown Label",
    ):
        problems.append(
            "Zone Strip Unknown Anchor dynamicLabelValue does not bind "
            "_ThreeTests[Zone Strip Unknown Label]"
        )
    return problems


def zone_strip_error_problems(vis: dict) -> list[str]:
    """Verify error-bar range bindings, colours and point marker on the zone strip."""
    problems = []
    errors = vis.get("objects", {}).get("error", [])
    for series, hex_colour in (
        ("Zone Strip Inside", "#1A8040"),
        ("Zone Strip Crossing", "#111111"),
    ):
        props = series_props(errors, f"_ThreeTests.{series}")
        if literal(props.get("enabled")) != "true":
            problems.append(f"{series} error bars are not enabled")
        if literal(props.get("barShow")) != "true":
            problems.append(f"{series} error barShow is not true")
        bar_colour = literal(props.get("barColor", {}).get("solid", {}).get("color"))
        if (
            literal(props.get("barMatchSeriesColor")) == "true"
            or (bar_colour or "").upper() != f"'{hex_colour}'"
        ):
            problems.append(f"{series} barColor is {bar_colour}, not '{hex_colour}'")
        explicit = props.get("errorRange", {}).get("explicit", {})
        if literal(explicit.get("isRelative")) != "false":
            problems.append(f"{series} errorRange isRelative is not false")
        lower = measure_ref(explicit.get("lowerBound"))
        upper = measure_ref(explicit.get("upperBound"))
        if lower[1] != "Zone Pos Hot" or lower[0] not in ("_Measures", "_ThreeTests"):
            problems.append(f"{series} lowerBound is {lower}, not Zone Pos Hot")
        if upper[1] != "Zone Pos Cold" or upper[0] not in ("_Measures", "_ThreeTests"):
            problems.append(f"{series} upperBound is {upper}, not Zone Pos Cold")
    point_props = series_props(errors, "_ThreeTests.Zone Strip Point")
    if literal(point_props.get("enabled")) != "true":
        problems.append("Zone Strip Point error bars are not enabled")
    if literal(point_props.get("markerShow")) != "true":
        problems.append("Zone Strip Point markerShow is not true")
    if literal(point_props.get("markerShape")) != "'circle'":
        problems.append(
            "Zone Strip Point markerShape is "
            f"{literal(point_props.get('markerShape'))}, not 'circle'"
        )
    point_explicit = point_props.get("errorRange", {}).get("explicit", {})
    if literal(point_explicit.get("isRelative")) != "false":
        problems.append("Zone Strip Point errorRange isRelative is not false")
    for bound in ("lowerBound", "upperBound"):
        if measure_ref(point_explicit.get(bound)) != (
            "_ThreeTests",
            "Zone Strip Point",
        ):
            problems.append(
                f"Zone Strip Point {bound} is {measure_ref(point_explicit.get(bound))}, "
                "not ('_ThreeTests', 'Zone Strip Point')"
            )
    return problems


def zone_strip_line_problems(vis: dict) -> list[str]:
    """Verify the four opaque zone reference lines with non-colliding label sides."""
    problems = []
    lines = vis.get("objects", {}).get("y1AxisReferenceLine", [])
    if len(lines) != len(ZONE_STRIP_LINES):
        problems.append(
            f"zone strip has {len(lines)} y1AxisReferenceLine entries, "
            f"not {len(ZONE_STRIP_LINES)}"
        )
    by_name: dict[str | None, list[dict]] = {}
    for line in lines:
        name = literal(line.get("properties", {}).get("displayName"))
        by_name.setdefault(name, []).append(line)
    for display_name, (expected_measure, expected_hpos) in ZONE_STRIP_LINES.items():
        matched = by_name.get(display_name, [])
        if not matched:
            problems.append(f"zone strip is missing {display_name} reference line")
            continue
        if len(matched) > 1:
            problems.append(f"zone strip has duplicate {display_name} reference line")
            continue
        props = matched[0].get("properties", {})
        if literal(props.get("show")) != "true":
            problems.append(f"zone strip {display_name} reference line is not shown")
        if literal(props.get("transparency")) != "0D":
            problems.append(
                f"zone strip {display_name} reference line transparency is "
                f"{literal(props.get('transparency'))}, not 0D"
            )
        if literal(props.get("dataLabelShow")) != "true":
            problems.append(
                f"zone strip {display_name} reference line dataLabelShow is not true"
            )
        if measure_ref(props.get("value")) != ("_ThreeTests", expected_measure):
            problems.append(
                f"zone strip {display_name} reference line value is "
                f"{measure_ref(props.get('value'))}, not ('_ThreeTests', {expected_measure!r})"
            )
        if literal(props.get("dataLabelHorizontalPosition")) != expected_hpos:
            problems.append(
                f"zone strip {display_name} reference line dataLabelHorizontalPosition is "
                f"{literal(props.get('dataLabelHorizontalPosition'))}, not {expected_hpos}"
            )
    return problems


def zone_strip_chrome_problems(
    container: dict, card: dict, page: dict, matrix_card: dict
) -> list[str]:
    """Verify title, annotation subtitle, alt text, disabled tooltip, card layout and NoFilter links."""
    problems = []
    containers = container["visual"].get("visualContainerObjects", {})
    title_props = object_props(containers.get("title", []))
    if (
        literal(title_props.get("show")) != "true"
        or literal(title_props.get("text")) != ZONE_STRIP_TITLE
    ):
        problems.append(f"zone strip title must show {ZONE_STRIP_TITLE}")
    sub_props = object_props(containers.get("subTitle", []))
    if literal(sub_props.get("show")) != "true" or measure_ref(
        sub_props.get("text")
    ) != ("_ThreeTests", "Zone Strip Note"):
        problems.append(
            "zone strip subTitle must show and bind _ThreeTests[Zone Strip Note]"
        )
    if alt_measure(container) != ZONE_STRIP_ALT:
        problems.append(
            f"zone strip alt text is {alt_measure(container)}, not {ZONE_STRIP_ALT}"
        )
    tooltip_entries = containers.get("visualTooltip", [])
    shown_off = [
        literal(entry.get("properties", {}).get("show")) == "false"
        for entry in tooltip_entries
    ]
    if not (shown_off and all(shown_off)):
        problems.append("zone strip visualTooltip must be off")
    cx, cy, cw, ch = (card["position"][k] for k in ("x", "y", "width", "height"))
    zx, zy, zw, zh = (container["position"][k] for k in ("x", "y", "width", "height"))
    pads = (zx - cx, zy - cy, (cx + cw) - (zx + zw), (cy + ch) - (zy + zh))
    if min(pads) < CARD_PADDING_PX:
        problems.append(f"zone strip padding {pads} is under {CARD_PADDING_PX} px")
    mc_y, mc_h = matrix_card["position"]["y"], matrix_card["position"]["height"]
    if cy < mc_y + mc_h + ZONE_STRIP_CARD_GAP_PX:
        problems.append(
            f"zone strip card y={cy} overlaps or crowds matrix card bottom "
            f"{mc_y + mc_h} (needs >= {ZONE_STRIP_CARD_GAP_PX} px gap)"
        )
    no_filters = {
        (entry["source"], entry["target"])
        for entry in page.get("visualInteractions", [])
        if entry.get("type") == "NoFilter"
    }
    for source, target in (
        (MATRIX, ZONE_STRIP),
        (ZONE_STRIP, MATRIX),
        (ZONE_STRIP, SCATTER),
        (ZONE_STRIP, SEAT_ROUTE),
    ):
        if (source, target) not in no_filters:
            problems.append(f"{source} -> {target} is missing NoFilter")
    return problems


def zone_strip_problems(
    container: dict, card: dict, page: dict, matrix_card: dict | None = None
) -> list[str]:
    """Verify the starlight zone strip chart's queries, error bars, reference lines, headings, padding and interactions."""
    vis = container["visual"]
    upper_card = visual(MATRIX_CARD) if matrix_card is None else matrix_card
    return (
        zone_strip_query_problems(vis, container)
        + zone_strip_error_problems(vis)
        + zone_strip_line_problems(vis)
        + zone_strip_chrome_problems(container, card, page, upper_card)
    )


def test_zone_strip_uses_expected_bars_reference_lines_and_layout():
    problems = zone_strip_problems(
        visual(ZONE_STRIP), visual(ZONE_STRIP_CARD), page_json()
    )
    assert not problems, "\n".join(problems)


def test_zone_strip_rule_fails_planted_mutations():
    strip = visual(ZONE_STRIP)
    card = visual(ZONE_STRIP_CARD)
    page = page_json()
    assert zone_strip_problems(strip, card, page) == []

    dropped_pick = copy.deepcopy(strip)
    dropped_pick["filterConfig"]["filters"] = [
        entry
        for entry in dropped_pick["filterConfig"]["filters"]
        if entry.get("field", {}).get("Measure", {}).get("Property") != "Top Pick"
    ]
    assert any("Top Pick" in p for p in zone_strip_problems(dropped_pick, card, page))

    dropped_earth = copy.deepcopy(strip)
    dropped_earth["visual"]["objects"]["y1AxisReferenceLine"] = [
        line
        for line in dropped_earth["visual"]["objects"]["y1AxisReferenceLine"]
        if literal(line.get("properties", {}).get("displayName")) != "'Earth'"
    ]
    assert any("Earth" in p for p in zone_strip_problems(dropped_earth, card, page))

    literal_mars = copy.deepcopy(strip)
    for line in literal_mars["visual"]["objects"]["y1AxisReferenceLine"]:
        if literal(line.get("properties", {}).get("displayName")) == "'Mars'":
            line["properties"]["value"] = {"expr": {"Literal": {"Value": "0.83D"}}}
    assert any("Mars" in p for p in zone_strip_problems(literal_mars, card, page))

    swapped_bounds = copy.deepcopy(strip)
    for entry in swapped_bounds["visual"]["objects"]["error"]:
        if entry.get("selector", {}).get("metadata") == "_ThreeTests.Zone Strip Inside":
            explicit = entry.get("properties", {}).get("errorRange", {}).get("explicit")
            if explicit:
                explicit["lowerBound"], explicit["upperBound"] = (
                    explicit["upperBound"],
                    explicit["lowerBound"],
                )
    assert any(
        "Zone Strip Inside" in p
        for p in zone_strip_problems(swapped_bounds, card, page)
    )

    wrong_colour = copy.deepcopy(strip)
    wrong_colour["visual"]["objects"]["error"].append(
        {
            "properties": {
                "barColor": {
                    "solid": {"color": {"expr": {"Literal": {"Value": "'#2A33EA'"}}}}
                }
            },
            "selector": {"metadata": "_ThreeTests.Zone Strip Crossing"},
        }
    )
    assert any(
        "Zone Strip Crossing" in p
        for p in zone_strip_problems(wrong_colour, card, page)
    )

    cramped = copy.deepcopy(strip)
    cramped["position"]["x"] = card["position"]["x"] + 8
    assert any("padding" in p for p in zone_strip_problems(cramped, card, page))

    crowded_card = copy.deepcopy(card)
    upper = visual(MATRIX_CARD)["position"]
    crowded_card["position"]["y"] = upper["y"] + upper["height"]
    assert any(
        "matrix card" in p for p in zone_strip_problems(strip, crowded_card, page)
    )

    no_subtitle = copy.deepcopy(strip)
    for entry in no_subtitle["visual"]["visualContainerObjects"]["subTitle"]:
        entry.get("properties", {})["show"] = {"expr": {"Literal": {"Value": "false"}}}
    assert any("subTitle" in p for p in zone_strip_problems(no_subtitle, card, page))

    wrong_anchor_name = copy.deepcopy(strip)
    for projection in wrong_anchor_name["visual"]["query"]["queryState"]["Y"][
        "projections"
    ]:
        if field_ref(projection.get("field", {})) == (
            "Measure",
            "_ThreeTests",
            "Zone Strip Unknown Anchor",
        ):
            projection["displayName"] = "Error not recorded"
    assert any(
        "Zone Strip Unknown Anchor displayName" in p
        for p in zone_strip_problems(wrong_anchor_name, card, page)
    )

    for pair in (
        (MATRIX, ZONE_STRIP),
        (ZONE_STRIP, MATRIX),
        (ZONE_STRIP, SCATTER),
        (ZONE_STRIP, SEAT_ROUTE),
    ):
        dropped_link = copy.deepcopy(page)
        dropped_link["visualInteractions"] = [
            entry
            for entry in dropped_link["visualInteractions"]
            if (entry.get("source"), entry.get("target")) != pair
        ]
        assert any(
            f"{pair[0]} -> {pair[1]}" in p
            for p in zone_strip_problems(strip, card, dropped_link)
        )


@pytest.mark.starter
def test_zone_strip_recount_covers_six_top_picks_earth_mars_and_toi_700_d():
    rows = three_tests_zone_strip()
    assert len(rows) == 6
    assert [row["PlanetName"] for row in rows] == TOP_PICKS_ORDER
    inside = [row["PlanetName"] for row in rows if row.get("inside") is not None]
    assert inside == ["Kepler-1649 c", "TRAPPIST-1 e", "Kepler-1229 b"]
    crossing = [row["PlanetName"] for row in rows if row.get("crossing") is not None]
    assert crossing == ["TOI-700 d", "GJ 3378 b"]
    for row in rows:
        if row["PlanetName"] in crossing:
            assert row["hot_end"] < 0
        assert abs(row["earth"] - 0.089604) < 1e-4
        assert 0.83 < row["mars"] < 0.835
        assert row["note"].startswith(
            "A zone position between 0 (hot) and 1 (cold) passes the test"
        )
        assert "TOI-700 d" in row["note"]
        assert "Observe now" in row["note"]
    unknown = [row for row in rows if row.get("unknown_label") is not None]
    assert [row["PlanetName"] for row in unknown] == ["Kepler-62 f"]
    assert unknown[0]["unknown_label"] == "error given as 0"
    [alt] = three_tests_zone_strip_alt()
    assert alt["measure"] == ZONE_STRIP_ALT
    assert "error given as 0" in alt["alt_text"]
    assert "lacks an error" not in alt["alt_text"]
    assert len(alt["alt_text"]) < 250
