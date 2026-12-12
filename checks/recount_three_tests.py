"""Three tests' recounts from the organisers' CSVs, one function per query in checks/numbers/three_tests.json."""

import math
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd
from recount import (
    DEFINITIONS,
    FIRST_MARK,
    alt_top_picks,
    candidates,
    decimals,
    definition_ranks,
    load,
    rank_cells,
    starlight_zero_keys,
    top_pick_ranks,
    whole,
)

DECK = "Each circle holds the planets that pass one test; its area is their number"
HEADER_ALT = "Alt Three Tests Header"


def three_tests_header() -> list[dict]:
    planets = load("FactPlanet")
    shortlist = int(planets["IsBaselineCandidate"].sum())
    title = f"Three tests narrow {len(planets):,} planets to {shortlist:,}"
    return [{"title": title, "deck": DECK}]


def three_tests_header_alt() -> list[dict]:
    [row] = three_tests_header()
    return [{"measure": HEADER_ALT, "alt_text": f"{row['title']}. {row['deck']}"}]


STAR_RANGE = (2300, 7500)
ROCKY = (0.5, 1.6)
IN_ZONE = "In zone"
FIRST_FAILS = {
    1: "Too big",
    2: "Too small",
    3: "No size",
    4: "Rocky too hot",
    5: "Rocky too cold",
    6: "Rocky no zone",
    7: "Passes both",
}
POINTS_PER_CIRCLE = 1441
ANGLES_PER_CIRCLE = 1440
STAR_RADIUS = 285
ROCKY_TURN_DEG = 140
GRID_STEPS = 20000
CIRCLE_NAMES = ("Star", "Rocky", "Zone")
SUN_PLANETS = ("Venus", "Earth", "Mars")
LENS_SIDES = {"left": (1, 11), "right": (12, 21)}
EARTH_PX = 8.5
MEASURED = "Measured"
GREEN = "%231A8040"
WHITE = "%23FFFFFF"
INK = "%23111111"
GREY = "%235C5C5C"
SVG_HEAD = (
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' "
    "width='88' height='32' viewBox='0 0 88 32'>"
)
SEAT_ROUTE = "The Shortlist"
SEAT_LABEL = "See its rank"
OUTSIDE_PLANET = "Kepler-22 b"
MATRIX_GREEN = "#1A8040"
MATRIX_INK = "#111111"
ZONE_STRIP_HOT_EDGE = 0
ZONE_STRIP_COLD_EDGE = 1
ZONE_STRIP_ZERO_LABEL = "error given as 0"
ZONE_STRIP_BLANK_LABEL = "error not recorded"
ZONE_STRIP_ALT = "Alt Zone Strip"


def tested() -> pd.DataFrame:
    """Each planet with the three tests it passes, from the starter's columns."""
    stars = load("DimStar")[["StarKey", "StarTempK"]]
    frame = load("FactPlanet").merge(
        stars, on="StarKey", how="left", validate="many_to_one"
    )
    frame["star"] = frame["StarTempK"].between(*STAR_RANGE)
    frame["no_temperature"] = frame["StarTempK"].isna()
    frame["rocky"] = frame["RadiusEarth"].between(*ROCKY)
    frame["zone"] = frame["HZStatus"] == IN_ZONE
    return frame


def first_fail_order(planet: pd.Series) -> int:
    radius, status = planet["RadiusEarth"], planet["HZStatus"]
    if pd.isna(radius):
        return 3
    if radius > ROCKY[1]:
        return 1
    if radius < ROCKY[0]:
        return 2
    return {"Too hot": 4, "Too cold": 5, IN_ZONE: 7}.get(status, 6)


def first_fail() -> list[dict]:
    orders = load("FactPlanet").apply(first_fail_order, axis=1).value_counts()
    return [
        {"FirstFailOrder": order, "FirstFail": FIRST_FAILS[order], "planets": int(n)}
        for order, n in sorted(orders.items())
    ]


def three_tests() -> list[dict]:
    frame = tested()
    none = ~frame["star"] & ~frame["rocky"] & ~frame["zone"]
    rocky_not_star = frame["rocky"] & ~frame["star"]
    named = frame[rocky_not_star & ~frame["no_temperature"]]["PlanetName"]
    return [
        {
            "star": int(frame["star"].sum()),
            "rocky": int(frame["rocky"].sum()),
            "zone": int(frame["zone"].sum()),
            "all_three": int((frame["star"] & frame["rocky"] & frame["zone"]).sum()),
            "none": int(none.sum()),
            "none_no_temperature": int((none & frame["no_temperature"]).sum()),
            "rocky_not_star": int(rocky_not_star.sum()),
            "rocky_not_star_no_temperature": int(
                (rocky_not_star & frame["no_temperature"]).sum()
            ),
            "rocky_not_star_hottest": float(frame[rocky_not_star]["StarTempK"].max()),
            "rocky_not_star_names": ", ".join(sorted(named, key=str.casefold)),
            "zone_not_star": int((frame["zone"] & ~frame["star"]).sum()),
        }
    ]


def circle_outline() -> list[dict]:
    """What the area-true circles must hold: each circle's area its test's count, the rocky and
    zone circles' lens the 21, the rocky circle's overlap with the star circle the rocky planets
    that pass the star test, the zone circle inside the star circle (every planet in the zone
    passes the star test), and 1,441 outline points per circle, each on its circle, at 1,440
    distinct angles a quarter degree apart: the 1,441st point repeats the first, so each outline
    closes. Every point is plotted once, under its own Point, the scatter's Details field."""
    frame = tested()
    counts = {name: int(frame[name].sum()) for name in ("star", "rocky", "zone")}
    return [
        {
            "star_planets": counts["star"],
            "rocky_planets": counts["rocky"],
            "zone_planets": counts["zone"],
            "star_area": counts["star"],
            "rocky_area": counts["rocky"],
            "zone_area": counts["zone"],
            "rocky_zone_lens": int((frame["rocky"] & frame["zone"]).sum()),
            "star_rocky_overlap": int((frame["rocky"] & frame["star"]).sum()),
            "zone_inside_star": bool(not (frame["zone"] & ~frame["star"]).any()),
            "points": POINTS_PER_CIRCLE * len(counts),
            "plotted_rows": POINTS_PER_CIRCLE * len(counts),
            "distinct_details": POINTS_PER_CIRCLE * len(counts),
            "points_per_circle_min": POINTS_PER_CIRCLE,
            "points_per_circle_max": POINTS_PER_CIRCLE,
            "angles_per_circle_min": ANGLES_PER_CIRCLE,
            "angles_per_circle_max": ANGLES_PER_CIRCLE,
            "closed": True,
            "on_circle": True,
        }
    ]


def counted(value: int) -> str:
    return f"{value:,}"


def svg_place(value: float) -> str:
    """A coordinate as DAX's FORMAT "0.000" writes it."""
    return decimals(float(f"{value:.15g}"), 3)


def rounded(value: float) -> float:
    """A value as DAX's ROUND ( value, 3 ) gives it: halves away from zero."""
    return float(
        Decimal(repr(float(value))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    )


def lens_areas(r1: float, r2: float, d: np.ndarray) -> np.ndarray:
    a1 = r1 * r1 * np.arccos(np.clip((d * d + r1 * r1 - r2 * r2) / (2 * d * r1), -1, 1))
    a2 = r2 * r2 * np.arccos(np.clip((d * d + r2 * r2 - r1 * r1) / (2 * d * r2), -1, 1))
    kite = (-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2)
    return a1 + a2 - 0.5 * np.sqrt(np.maximum(0, kite))


def grid_distance(low: float, high: float, gap) -> float:
    """The distance on CircleOutline's grid of GRID_STEPS steps whose area gap is smallest."""
    d = low + (high - low) * np.arange(GRID_STEPS + 1) / GRID_STEPS
    return float(d[np.argmin(gap(d))])


def three_tests_circles() -> list[dict]:
    """Each Euler circle's count, centre and radius in chart units, as CircleOutline finds them:
    the star circle 285 units across its radius at 0, 0, each area its test's count, the rocky
    circle at 140 degrees from the star circle's centre and the zone circle level with it."""
    frame = tested()
    n = {name: int(frame[name].sum()) for name in ("star", "rocky", "zone")}
    rocky_star = int((frame["rocky"] & frame["star"]).sum())
    rocky_zone = int((frame["rocky"] & frame["zone"]).sum())
    scale = STAR_RADIUS / math.sqrt(n["star"] / math.pi)
    rs, rr, rz = (scale * math.sqrt(n[name] / math.pi) for name in n)
    zone_gap = grid_distance(
        abs(rr - rz) + 0.01,
        rr + rz - 0.01,
        lambda d: np.abs(lens_areas(rr, rz, d) - rocky_zone * scale * scale),
    )
    star_gap = grid_distance(
        rs - rr + 0.01,
        rs + rr - 0.01,
        lambda d: np.abs(
            math.pi * rr * rr
            - lens_areas(rs, rr, d)
            - (n["rocky"] - rocky_star) * scale * scale
        ),
    )
    turn = math.radians(ROCKY_TURN_DEG)
    rx, ry = star_gap * math.cos(turn), star_gap * math.sin(turn)
    centres = ((0.0, 0.0), (rx, ry), (rx + zone_gap, ry))
    return [
        {
            "circle": name,
            "order": order,
            "planets": n[name.lower()],
            "centre_x": rounded(cx),
            "centre_y": rounded(cy),
            "radius": rounded(r),
        }
        for order, (name, (cx, cy), r) in enumerate(
            zip(CIRCLE_NAMES, centres, (rs, rr, rz)), start=1
        )
    ]


def sun_line() -> str:
    sun = load("RefSolarSystem")
    temperature = sun[sun["PlanetName"].isin(SUN_PLANETS)]["StarTempK"].max()
    return f"the Sun: {whole(temperature)} K"


def three_tests_star_card() -> list[dict]:
    [row] = three_tests()
    return [{"count": counted(row["star"]), "sun": sun_line()}]


def three_tests_rocky_card() -> list[dict]:
    [row] = three_tests()
    return [{"count": counted(row["rocky"])}]


def zone_rocky() -> int:
    frame = tested()
    return int((frame["zone"] & frame["rocky"]).sum())


def three_tests_zone_card() -> list[dict]:
    [row] = three_tests()
    return [
        {
            "count": counted(row["zone"]),
            "rocky": f"{counted(zone_rocky())} of them rocky-sized",
        }
    ]


def fails() -> dict[int, int]:
    return {row["FirstFailOrder"]: row["planets"] for row in first_fail()}


def size_fail() -> str:
    n = fails()
    big, small, unknown = (n.get(order, 0) for order in (1, 2, 3))
    return (
        f"{counted(big + small + unknown)} fail on size: {counted(big)} too big, "
        f"{counted(small)} too small, {counted(unknown)} with no radius"
    )


def zone_fail() -> str:
    n = fails()
    hot, cold, unknown = (n.get(order, 0) for order in (4, 5, 6))
    return (
        f"{counted(hot + cold + unknown)} rocky-sized fail zone test: "
        f"{counted(hot)} too hot, {counted(cold)} too cold, "
        f"{counted(unknown)} unknown"
    )


def three_tests_size_fail() -> list[dict]:
    return [{"label": size_fail()}]


def three_tests_zone_fail() -> list[dict]:
    return [{"label": zone_fail()}]


def hero() -> str:
    [row] = three_tests()
    return counted(row["all_three"])


def three_tests_hero() -> list[dict]:
    return [{"hero": hero()}]


def notes() -> str:
    frame = tested()
    none = ~frame["star"] & ~frame["rocky"] & ~frame["zone"]
    rocky_not_star = frame[frame["rocky"] & ~frame["star"]]
    recorded = rocky_not_star[~rocky_not_star["no_temperature"]]
    hottest = whole(recorded["StarTempK"].max())
    if recorded["StarTempK"].nunique() == 1:
        orbit = f"orbit a {hottest} K star."
    else:
        orbit = f"orbit stars up to {hottest} K."
    zone_not_star = int((frame["zone"] & ~frame["star"]).sum())
    if zone_not_star:
        zone = f"{counted(zone_not_star)} planets in the zone fail the star test."
    else:
        zone = "Zone edges exist only for 2,300 to 7,500 K stars."
    return (
        f"{counted(int(none.sum()))} pass none on the data recorded; "
        f"{counted(int((none & frame['no_temperature']).sum()))} of them have no star "
        f"temperature. {counted(len(rocky_not_star))} rocky planets fail the star test: "
        f"{counted(int(rocky_not_star['no_temperature'].sum()))} have no star temperature "
        f"recorded, {counted(len(recorded))} {orbit} {zone}"
    )


def three_tests_notes() -> list[dict]:
    return [{"notes": notes()}]


def lens_circle(side: str, row: dict) -> str:
    r = EARTH_PX * row["RadiusEarth"]
    fill = GREEN if row["RadiusSource"] == MEASURED else WHITE
    circle = (
        f"<circle cx='{66 if side == 'left' else 24}' cy='16' r='{svg_place(r)}' "
        f"fill='{fill}' stroke='{GREEN}' stroke-width='2.2'/>"
    )
    if side == "left":
        line = (
            f"<line x1='0' y1='16' x2='{svg_place(62 - r)}' y2='16' "
            f"stroke='{GREY}' stroke-width='1'/>"
        )
        return f"{SVG_HEAD}{line}{circle}</svg>"
    line = (
        f"<line x1='{svg_place(28 + r)}' y1='16' x2='88' y2='16' "
        f"stroke='{GREY}' stroke-width='1'/>"
    )
    return f"{SVG_HEAD}{circle}{line}</svg>"


def lens_rows(side: str) -> list[dict]:
    low, high = LENS_SIDES[side]
    return [
        {
            "rank": row["ShortlistRank"],
            "rank_text": str(row["ShortlistRank"]),
            "planet": row["PlanetName"],
            "size": row["RadiusSource"],
            "circle": lens_circle(side, row),
        }
        for row in candidates()
        if low <= row["ShortlistRank"] <= high
    ]


def three_tests_lens_left() -> list[dict]:
    return lens_rows("left")


def three_tests_lens_right() -> list[dict]:
    return lens_rows("right")


def earth_radius() -> float:
    sun = load("RefSolarSystem")
    return float(sun[sun["PlanetName"] == "Earth"]["RadiusEarth"].max())


def three_tests_earth() -> list[dict]:
    r = EARTH_PX * earth_radius()
    circle = (
        f"<circle cx='24' cy='16' r='{svg_place(r)}' fill='{WHITE}' stroke='{INK}' "
        "stroke-width='2.2'/>"
    )
    line = (
        f"<line x1='{svg_place(28 + r)}' y1='16' x2='88' y2='16' "
        f"stroke='{GREY}' stroke-width='1'/>"
    )
    return [{"circle": f"{SVG_HEAD}{circle}{line}</svg>", "label": "Earth, for size"}]


def seat_states() -> list[tuple[str, dict | None]]:
    """The route's three states: nothing selected, rank 1 selected, and a planet outside the
    21 selected; the route applies only when exactly one of the 21 is selected."""
    first = next(row for row in candidates() if row["ShortlistRank"] == 1)
    return [
        ("none", None),
        ("rank 1", first),
        ("a planet outside the 21", None),
    ]


def by_selection(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda row: row["selection"].casefold())


def three_tests_seat() -> list[dict]:
    return by_selection(
        [
            {"selection": state, "label": SEAT_LABEL if planet else " "}
            for state, planet in seat_states()
        ]
    )


def three_tests_seat_route() -> list[dict]:
    return by_selection(
        [
            {"selection": state, "route": SEAT_ROUTE if planet else None}
            for state, planet in seat_states()
        ]
    )


def circles_alt() -> str:
    [row] = three_tests()
    return (
        f"Three circles drawn to scale: {counted(row['star'])} planets pass the star "
        f"test, {counted(row['rocky'])} are rocky-sized and {counted(row['zone'])} sit "
        "in the habitable zone; the rocky and zone circles share "
        f"{counted(zone_rocky())}."
    )


def lens_alt(side: str) -> str:
    low, high = LENS_SIDES[side]
    rows = lens_rows(side)
    measured = sum(row["size"] == MEASURED for row in rows)
    return (
        f"The lens enlarged, ranks {low} to {high} of the {hero()} that pass all three "
        "tests, each circle sized by radius: filled where measured "
        f"({counted(measured)}), hollow where estimated from mass "
        f"({counted(high - low + 1 - measured)})."
    )


def three_tests_alt_text() -> list[dict]:
    [row] = three_tests()
    [star] = three_tests_star_card()
    [zone] = three_tests_zone_card()
    first = next(planet for state, planet in seat_states() if planet)
    rocky = f"{counted(row['rocky'])} planets are rocky-sized, 0.5 to 1.6 times Earth's size."
    earth = (
        "Earth, for size: a hollow ink circle at the lens circles' scale, radius "
        f"{decimals(earth_radius(), 1)} × Earth."
    )
    label_none = (
        f"Blank until one of the {hero()} in the matrix is selected; then See its rank "
        "opens its rank on The Shortlist."
    )
    label_one = f"See its rank: rank {first['ShortlistRank']} on The Shortlist."
    route_none = (
        f"Does nothing until one of the {hero()} in the matrix is selected; then it "
        "opens that planet on The Shortlist"
    )
    route_one = (
        f"Opens rank {first['ShortlistRank']}, {first['PlanetName']}, on The Shortlist"
    )
    texts = [
        ("Alt Three Tests Circles", circles_alt()),
        (
            "Alt Three Tests Star Card",
            f"{star['count']} planets orbit a star of 2,300 to 7,500 K; {star['sun']}.",
        ),
        ("Alt Three Tests Rocky Card", rocky),
        (
            "Alt Three Tests Zone Card",
            f"{zone['count']} planets sit in the habitable zone; {zone['rocky']}.",
        ),
        (
            "Alt Three Tests Size Fail",
            f"{size_fail()}: every planet outside the rocky circle.",
        ),
        (
            "Alt Three Tests Zone Fail",
            f"{zone_fail()}: the rocky circle's part outside the zone circle.",
        ),
        (
            "Alt Three Tests Hero",
            f"{hero()} planets pass all three tests, as Earth does.",
        ),
        ("Alt Three Tests Notes", notes()),
        ("Alt Three Tests Lens Left", lens_alt("left")),
        ("Alt Three Tests Lens Right", lens_alt("right")),
        ("Alt Three Tests Earth", earth),
        ("Alt Three Tests Seat Label", label_none),
        ("Alt Three Tests Seat Label", label_one),
        ("Alt Three Tests Seat Route", route_none),
        ("Alt Three Tests Seat Route", route_one),
    ]
    return [
        {"measure": measure, "alt_text": text}
        for measure, text in sorted(
            texts, key=lambda pair: (pair[0].casefold(), pair[1].casefold())
        )
    ]


def three_tests_sensitivity() -> list[dict]:
    """Six top picks across the five rankings, in shortlist order then definition order."""
    picks = top_pick_ranks()
    cells = rank_cells(definition_ranks())
    rows = []
    for index, row in picks.iterrows():
        for definition in DEFINITIONS:
            cell = cells.at[index, definition.order]
            rows.append(
                {
                    "ShortlistRank": int(row["ShortlistRank"]),
                    "PlanetName": row["PlanetName"],
                    "DefinitionOrder": definition.order,
                    "Header": definition.header,
                    "rank": cell,
                    "colour": MATRIX_GREEN
                    if cell.startswith(FIRST_MARK)
                    else MATRIX_INK,
                }
            )
    return rows


def three_tests_matrix_alt() -> list[dict]:
    return [{"measure": "Alt Top Picks", "alt_text": alt_top_picks()}]


def solar_zone_positions() -> dict[str, float]:
    """Earth and Mars habitable-zone positions from RefSolarSystem."""
    sun = load("RefSolarSystem").set_index("PlanetName")
    return {name: float(sun.at[name, "HZPosition"]) for name in ("Earth", "Mars")}


def zone_strip_picks() -> list[dict]:
    """The six top picks in shortlist order, with None where starlight errors are missing or given as 0."""
    keys = set(top_pick_ranks()["PlanetKey"])
    return [row for row in candidates() if row["PlanetKey"] in keys]


def zone_strip_status(row: dict) -> str:
    """Whether a candidate's starlight range stays inside, crosses a zone edge, or is unknown."""
    if row["StarlightRangeKnown"] != 1:
        return "unknown"
    if (
        row["ZonePosHot"] >= ZONE_STRIP_HOT_EDGE
        and row["ZonePosCold"] <= ZONE_STRIP_COLD_EDGE
    ):
        return "inside"
    return "crossing"


def zone_strip_note(picks: list[dict]) -> str:
    """Explain the zone strip edges and cite the highest Earth-Similarity crossing top pick."""
    crossing = [row for row in picks if zone_strip_status(row) == "crossing"]
    example = (
        max(crossing, key=lambda row: (row["EarthSimilarity"], -row["ShortlistRank"]))
        if crossing
        else None
    )
    tail = (
        f", as {example['PlanetName']} ({decimals(example['ZonePosHot'], 2)} to "
        f"{decimals(example['ZonePosCold'], 2)}) shows."
        if example
        else "."
    )
    return (
        f"A zone position between {ZONE_STRIP_HOT_EDGE} (hot) and "
        f"{ZONE_STRIP_COLD_EDGE} (cold) passes the test; ranges crossing an edge "
        f"keep planets out of Observe now{tail}"
    )


def three_tests_zone_strip() -> list[dict]:
    """Six top picks with their zone positions, ranges, edges, solar references and note."""
    picks = zone_strip_picks()
    zero_keys = starlight_zero_keys()
    sun = solar_zone_positions()
    note = zone_strip_note(picks)
    rows = []
    for row in picks:
        status = zone_strip_status(row)
        known = status != "unknown"
        zone_pos = float(row["HZPosition"])
        rows.append(
            {
                "ShortlistRank": int(row["ShortlistRank"]),
                "PlanetName": row["PlanetName"],
                "order": int(row["ShortlistRank"]),
                "zone_pos": zone_pos,
                "hot_end": float(row["ZonePosHot"]) if known else None,
                "cold_end": float(row["ZonePosCold"]) if known else None,
                "inside": zone_pos if status == "inside" else None,
                "crossing": zone_pos if status == "crossing" else None,
                "unknown_anchor": zone_pos if status == "unknown" else None,
                "unknown_label": (
                    ZONE_STRIP_ZERO_LABEL
                    if row["PlanetKey"] in zero_keys
                    else ZONE_STRIP_BLANK_LABEL
                )
                if status == "unknown"
                else None,
                "hot_edge": ZONE_STRIP_HOT_EDGE,
                "cold_edge": ZONE_STRIP_COLD_EDGE,
                "earth": sun["Earth"],
                "mars": sun["Mars"],
                "note": note,
            }
        )
    return rows


def three_tests_zone_strip_alt() -> list[dict]:
    """Alt text summarising the starlight zone strip across the six top picks."""
    picks = zone_strip_picks()
    zero_keys = starlight_zero_keys()
    sun = solar_zone_positions()
    inside = [row for row in picks if zone_strip_status(row) == "inside"]
    crossing = [row for row in picks if zone_strip_status(row) == "crossing"]
    unknown = [row for row in picks if zone_strip_status(row) == "unknown"]
    zero_err = [row for row in unknown if row["PlanetKey"] in zero_keys]
    blank_err = [row for row in unknown if row["PlanetKey"] not in zero_keys]
    crossing_text = ", ".join(
        f"{row['PlanetName']} {decimals(row['ZonePosHot'], 2)} to "
        f"{decimals(row['ZonePosCold'], 2)}"
        for row in crossing
    )
    zero_names = ", ".join(
        f"{row['PlanetName']} at {decimals(row['HZPosition'], 2)}" for row in zero_err
    )
    blank_names = ", ".join(
        f"{row['PlanetName']} at {decimals(row['HZPosition'], 2)}" for row in blank_err
    )
    zero_text = (
        f" and {len(zero_err)} {'has' if len(zero_err) == 1 else 'have'} "
        f"error given as 0 ({zero_names})"
        if zero_err
        else ""
    )
    blank_text = (
        f" and {len(blank_err)} {'has' if len(blank_err) == 1 else 'have'} "
        f"error not recorded ({blank_names})"
        if blank_err
        else ""
    )
    alt_text = (
        f"Starlight zone positions ({ZONE_STRIP_HOT_EDGE} hot to "
        f"{ZONE_STRIP_COLD_EDGE} cold) for {len(picks)} top picks: "
        f"{len(inside)} stay inside, {len(crossing)} cross an edge "
        f"({crossing_text}){zero_text}{blank_text}; "
        f"Earth {decimals(sun['Earth'], 2)}, Mars {decimals(sun['Mars'], 2)}."
    )
    return [{"measure": ZONE_STRIP_ALT, "alt_text": alt_text}]
