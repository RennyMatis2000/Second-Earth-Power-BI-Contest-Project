"""The Shortlist's recounts from the organisers' CSVs, one function per query in checks/numbers/shortlist.json."""

import math
from decimal import Decimal

from recount import (
    ROCKY_MAX,
    ROCKY_MIN,
    STAR_TEMP,
    TIER_ORDER,
    alt_rows,
    candidates,
    card_colour,
    decimals,
    fixed,
    half_up,
    load,
    lower_first,
    size_range_text,
    starlight_zero_keys,
    the_ask,
    verdict_text,
    whole,
    zone_chance_text,
)

READY_TIER = "Observe now"
DECK = (
    "Ranked by action tier, then Earth similarity; certainty ranges and missing "
    "data set what to observe first."
)
HEADER_ALT = "Alt Shortlist Header"


def shortlist_header() -> list[dict]:
    rows = candidates()
    ready = sum(row["ActionTier"] == READY_TIER for row in rows)
    first = next(row["PlanetName"] for row in rows if row["ShortlistRank"] == 1)
    title = f"{ready:,} of the {len(rows):,} are ready to observe now, {first} first"
    return [{"title": title, "deck": DECK}]


def shortlist_header_alt() -> list[dict]:
    [row] = shortlist_header()
    return [{"measure": HEADER_ALT, "alt_text": f"{row['title']}. {row['deck']}"}]


FLAGS = {
    1: "Size estimated",
    2: "Mass an upper limit",
    3: "Zone extrapolated",
    4: "Starlight error given as 0",
    5: "Starlight error not recorded",
}
MINIMUM_MASS = "Msini"


def seat_flags() -> list[dict]:
    """What is estimated or missing for the 21, one row per flag on the flag bar."""
    stars = load("DimStar")[["StarKey", "HZModelRange"]]
    planets = load("FactPlanet").merge(
        stars, on="StarKey", how="left", validate="many_to_one"
    )
    picked = planets[planets["IsBaselineCandidate"]]
    low, high = picked["InsolationLower"], picked["InsolationUpper"]
    flagged = {
        1: picked[picked["RadiusSource"] == "Estimated"],
        2: picked[picked["MassSource"] == "Upper limit"],
        3: picked[picked["HZModelRange"] == "Extrapolated"],
        4: picked[low.notna() & high.notna() & ((low == 0) | (high == 0))],
        5: picked[low.isna() | high.isna()],
    }
    return [
        {
            "FlagOrder": order,
            "Flag": FLAGS[order],
            "planets": len(group),
            "from_minimum_mass": int((group["MassType"] == MINIMUM_MASS).sum())
            if order == 1
            else 0,
            "names": ", ".join(sorted(group["PlanetName"], key=str.casefold)),
        }
        for order, group in flagged.items()
        if len(group)
    ]


ROW_RADIUS = {1: 286, 2: 372, 3: 458, 4: 544}
SUN_ROW = 184
SUN_ORDER = ("Venus", "Earth", "Mars")
SPREAD_PER_RADIUS = 14
SPREAD_GAP = 5
TO_DEGREES = 180 / math.pi
MOVED = math.degrees(0.015)
SIZE_FLOOR_PX = 1.36
LARGEST_PX = 19.73
LABEL_GAP = 5
RING_CLEAR = 27
LABEL_CHAR = 7.6
LABEL_HEIGHT = 16
LABEL_DROP = 12.8
SUN_LABEL_GAP = 3
SUN_LABEL_HALF = 6.5
SUN_LABEL_DROP = 15.4
LANE_GAP = 9
RANGE_PX = 10
STEM_PX = 4
JOIN_PX = 3
MOVE_MARGIN = 4
OPEN_END_STEPS = 4
OPEN_END_REACH = (8, 18)
PART_BASE = {"range": 0, "stem": 400, "end": 700, "true": 800, "join": 900}
RANGE_PARTS = ("range", "stem", "join")
HIT_AREA = 1
EMPTY_NOTE = "No candidate in this tier has this flag"
TIER_COLOUR = {
    "Observe now": "habitable green",
    "Re-measure first": "charcoal",
    "Measure size first": "canvas",
    "Hold": "context dot",
}
TIER_SIZE = {
    "Observe now": 10.0,
    "Re-measure first": 3.0,
    "Measure size first": 3.0,
    "Hold": 0.5,
}
EARTH_BAR_ANCHOR = 1.88
VERDICT_TEXT_COLOUR = {
    "Observe now": "habitable green",
    "Re-measure first": "charcoal",
    "Measure size first": "grey",
    "Hold": "grey",
}
TIER_REASONS = {
    "Observe now": "measured size; whole range rocky and in the zone",
    "Re-measure first": "a size or starlight range crosses a limit",
    "Measure size first": "size estimated from mass, never measured",
    "Hold": "astronomers dispute the planet exists",
}
REASON_COLUMNS = {
    "Observe now": "observe_now",
    "Re-measure first": "re_measure_first",
    "Measure size first": "measure_size_first",
    "Hold": "hold",
}
ALT_TIERS = {
    "Observe now": "Alt Tier Observe Now",
    "Re-measure first": "Alt Tier Re-measure First",
    "Measure size first": "Alt Tier Measure Size First",
    "Hold": "Alt Tier Hold",
}
STAR_WORDS = ((3900, "red dwarf"), (5300, "orange dwarf"), (6000, "Sun-like star"))
HOTTER_STAR = "hotter star"
TABLE_STAR_WORDS = (
    (3900, "Red dwarf"),
    (5300, "Orange dwarf"),
    (6000, "Sun-like star"),
)
TABLE_HOTTER_STAR = "Hotter star"
DRILLED = "TOI-700 d"
TIER_STATE = "Re-measure first"
FLAG_STATE = "Zone extrapolated"
EDGE_CROSSED, EDGE_KEPT = "ink", "context dot"
MINUS = "−"
SEAT_ANGLE_COLUMNS = (
    "ShortlistRank",
    "PlanetName",
    "ActionTierOrder",
    "RadiusEarth",
    "RowRadius",
    "SeatTrueAngle",
    "SeatAngle",
    "SeatX",
    "SeatY",
    "TrueX",
    "TrueY",
)


def place(radius: float, angle: float) -> tuple[float, float]:
    turn = math.radians(angle)
    return radius * math.cos(turn), radius * math.sin(turn)


def spread(row: list[dict]) -> None:
    """architecture.md's spread, as FactPlanet[SeatAngle] computes it: neighbours on a row keep
    (14 x RadiusEarth each + 5) chart units of arc apart, and each crowded run moves as little as it
    can, its mean angle staying put (the min-max fit of the true angles lifted by each seat's
    cumulative need)."""
    placed = sorted(row, key=lambda seat: (seat["HZPosition"], seat["ShortlistRank"]))
    widths = [SPREAD_PER_RADIUS * seat["RadiusEarth"] for seat in placed]
    radius = placed[0]["RowRadius"]
    shifts = [
        (2 * sum(widths[:at]) - widths[0] + widths[at] + SPREAD_GAP * at)
        / radius
        * TO_DEGREES
        for at in range(len(placed))
    ]
    lifted = [seat["SeatTrueAngle"] + shift for seat, shift in zip(placed, shifts)]
    for at, (seat, shift) in enumerate(zip(placed, shifts)):
        fitted = min(
            max(
                sum(lifted[first : last + 1]) / (last + 1 - first)
                for last in range(at, len(placed))
            )
            for first in range(at + 1)
        )
        seat["SeatAngle"] = fitted - shift


def seats() -> list[dict]:
    """The 21 seats as SeatPoint holds them, in rank order, with each row spread apart."""
    rows = candidates()
    facts = load("FactPlanet").set_index("PlanetName")
    for row in rows:
        row["MassType"] = facts.at[row["PlanetName"], "MassType"]
        row["Insolation"] = facts.at[row["PlanetName"], "Insolation"]
        row["RowRadius"] = ROW_RADIUS[row["ActionTierOrder"]]
        row["SeatTrueAngle"] = 180 * (1 - row["HZPosition"])
    for order in ROW_RADIUS:
        spread([row for row in rows if row["ActionTierOrder"] == order])
    for row in rows:
        row["SeatX"], row["SeatY"] = place(row["RowRadius"], row["SeatAngle"])
        row["TrueX"], row["TrueY"] = place(row["RowRadius"], row["SeatTrueAngle"])
    return sorted(rows, key=lambda row: row["ShortlistRank"])


def disc_area(radius: float, largest: float) -> float:
    """The scatter's size value that draws a marker's radius in proportion to the planet's:
    Desktop draws a radius of SIZE_FLOOR_PX plus a part in proportion to the square root of the
    value over the largest, so the value takes the floor's share off the radius before squaring."""
    return (radius - SIZE_FLOOR_PX * largest / LARGEST_PX) ** 2


def seat_label(row: dict) -> str:
    name = f" {row['PlanetName']}" if row["ActionTier"] == READY_TIER else ""
    mark = f" {row['ZoneFlag']}" if row["ZoneFlag"] else ""
    return f"{row['ShortlistRank']}{name}{mark}"


def seat_states(rows: list[dict]) -> list[tuple[int, str, set[str]]]:
    """The seats each exported click leaves: none, a tier, a flag."""
    return [
        (0, "every seat", {row["PlanetName"] for row in rows}),
        (
            1,
            f"tier {TIER_STATE}",
            {row["PlanetName"] for row in rows if row["ActionTier"] == TIER_STATE},
        ),
        (
            2,
            f"flag {FLAG_STATE}",
            {row["PlanetName"] for row in rows if row["ZoneFlag"]},
        ),
    ]


def shown_states(rows: list[dict]) -> list[tuple[int, str, dict]]:
    """The planet the panel shows and the ring marks: the clicked seat, else the drilled planet,
    else the best-ranked seat a tier or flag click leaves, else seat 1."""
    drilled = next(row for row in rows if row["PlanetName"] == DRILLED)
    tier = [row for row in rows if row["ActionTier"] == TIER_STATE]
    flag = [row for row in rows if row["ZoneFlag"]]
    return [
        (0, "default", rows[0]),
        (1, f"drill {DRILLED}", drilled),
        (2, f"tier {TIER_STATE}", tier[0]),
        (3, f"flag {FLAG_STATE}", flag[0]),
        (4, f"drill {DRILLED}, then seat {rows[0]['PlanetName']}", rows[0]),
        *[
            (10 + row["ShortlistRank"], f"seat {row['PlanetName']}", row)
            for row in rows
        ],
    ]


def shortlist_seat_angles() -> list[dict]:
    return [
        {name: row[name] for name in SEAT_ANGLE_COLUMNS}
        | {"ZonePosition": row["HZPosition"]}
        for row in seats()
    ]


def counted(points: int, details: set) -> dict:
    """A layer's drawn points beside its plotted rows and distinct Details values."""
    return {"points": points, "plotted_rows": points, "distinct_details": len(details)}


def px_per_radius(rows: list[dict]) -> float:
    return LARGEST_PX / max(row["RadiusEarth"] for row in rows)


def clicked_states(rows: list[dict]) -> list[tuple[int, str, set[str]]]:
    """The seats layer's states: a tier, a flag, and a click on a seat in the hit layer, which
    leaves the clicked seat alone in colour."""
    clicked = next(row for row in rows if row["ShortlistRank"] == 2)
    return [
        *seat_states(rows),
        (3, f"seat {clicked['PlanetName']}", {clicked["PlanetName"]}),
    ]


def seat_layer(
    rows: list[dict], states: list[tuple[int, str, set[str]]], colour: str
) -> list[dict]:
    largest = max(row["RadiusEarth"] for row in rows)
    return [
        {
            "ShortlistRank": row["ShortlistRank"],
            "PlanetName": row["PlanetName"],
            "Seat": seat_label(row),
            "ActionTier": row["ActionTier"],
            "across": row["SeatX"] if row["PlanetName"] in kept else None,
            "height": row["SeatY"] if row["PlanetName"] in kept else None,
            "area": disc_area(row["RadiusEarth"], largest),
            "colour": card_colour(colour or TIER_COLOUR[row["ActionTier"]]),
            "step": step,
            "state": state,
            **counted(
                len(kept),
                {seat_label(seat) for seat in rows if seat["PlanetName"] in kept},
            ),
        }
        for step, state, kept in states
        for row in rows
    ]


def shortlist_seats() -> list[dict]:
    rows = seats()
    return seat_layer(rows, clicked_states(rows), "")


def shortlist_ghost() -> list[dict]:
    """The seat ghost under the seats: every seat a tier or flag click leaves, in the ghost
    colour, at the seats' sizes; a click on a seat leaves it whole."""
    rows = seats()
    return seat_layer(rows, seat_states(rows), "ghost")


def shortlist_hit() -> list[dict]:
    """The hit layer: the clickable points over the seats, on SeatPoint, so a tier or flag click
    leaves only its seats' rows; every point has the same size value, so no target grows when a
    click leaves fewer rows."""
    rows = seats()
    return [
        {
            "ShortlistRank": row["ShortlistRank"],
            "PlanetName": row["PlanetName"],
            "across": row["SeatX"],
            "height": row["SeatY"],
            "area": HIT_AREA,
            "step": step,
            "state": state,
            **counted(len(kept), kept),
        }
        for step, state, kept in seat_states(rows)
        for row in rows
        if row["PlanetName"] in kept
    ]


def label_inset(row: dict, largest: float) -> float:
    """How far a seat's label centre sits inward of the seat: its near edge clears the disc by
    LABEL_GAP and the ring by RING_CLEAR, plus half the label's extent along the inward line."""
    across, height = row["SeatX"], row["SeatY"]
    radius = math.hypot(across, height)
    width = LABEL_CHAR * len(seat_label(row))
    return (
        max(LARGEST_PX / largest * row["RadiusEarth"] + LABEL_GAP, RING_CLEAR)
        + width / 2 * abs(across) / radius
        + LABEL_HEIGHT / 2 * abs(height) / radius
    )


def box_gap(
    x: float, y: float, centre: tuple[float, float], half_width: float
) -> float:
    """How far a point lies from a label's box, 0 inside it."""
    dx = max(abs(x - centre[0]) - half_width, 0)
    dy = max(abs(y - centre[1]) - LABEL_HEIGHT / 2, 0)
    return math.sqrt(dx * dx + dy * dy)


def label_place(row: dict, rows: list[dict], largest: float) -> dict:
    """Inward of the seat, unless that puts the label's box nearer another seat's centre than its
    own; then beside the seat at its height, toward the protractor's middle."""
    inset = label_inset(row, largest)
    scale = 1 - inset / math.hypot(row["SeatX"], row["SeatY"])
    inward = (row["SeatX"] * scale, row["SeatY"] * scale)
    half_width = LABEL_CHAR / 2 * len(seat_label(row))
    own = box_gap(row["SeatX"], row["SeatY"], inward, half_width)
    others = min(
        box_gap(seat["SeatX"], seat["SeatY"], inward, half_width)
        for seat in rows
        if seat["PlanetName"] != row["PlanetName"]
    )
    beside = int(own > others)
    clear = max(LARGEST_PX / largest * row["RadiusEarth"] + LABEL_GAP, RING_CLEAR)
    toward = 1 if row["SeatX"] < 0 else -1
    across, middle = (
        (row["SeatX"] + toward * (clear + half_width), row["SeatY"])
        if beside
        else inward
    )
    return {"inset": inset, "beside": beside, "across": across, "middle": middle}


def shortlist_labels() -> list[dict]:
    """The label layer: each seat's label point, inward of the seat toward the protractor's
    centre or beside it, raised by the seat's radius and the drop Desktop puts under a point to
    its label."""
    rows = seats()
    largest = max(row["RadiusEarth"] for row in rows)
    placed = {row["PlanetName"]: label_place(row, rows, largest) for row in rows}
    found = []
    for step, state, kept in seat_states(rows):
        shown = [row for row in rows if row["PlanetName"] in kept]
        for row in shown:
            place_ = placed[row["PlanetName"]]
            found.append(
                {
                    "ShortlistRank": row["ShortlistRank"],
                    "PlanetName": row["PlanetName"],
                    "Seat": seat_label(row),
                    "inset": place_["inset"],
                    "beside": place_["beside"],
                    "across": place_["across"],
                    "middle": place_["middle"],
                    "height": place_["middle"]
                    + LARGEST_PX / largest * row["RadiusEarth"]
                    + LABEL_DROP,
                    "step": step,
                    "state": state,
                    **counted(len(shown), {seat_label(seat) for seat in shown}),
                }
            )
    return found


def range_colour(hot: float, cold: float) -> str:
    """Ink when a range crosses a zone edge (hot end below 0 or cold end above 1), else grey."""
    return card_colour(EDGE_CROSSED if hot < 0 or cold > 1 else EDGE_KEPT)


def lanes(rows: list[dict]) -> dict[str, int]:
    """Each range's lane beside its row: a range that overlaps no other on its row takes lane 1;
    overlapping ranges take lanes 1, 2, ... from the narrowest, ties by rank, so no two
    overlapping ranges share a lane."""
    spans = {
        row["PlanetName"]: (
            row["ActionTierOrder"],
            max(row["ZonePosHot"], 0),
            min(row["ZonePosCold"], 1),
            row["ShortlistRank"],
        )
        for row in rows
        if row["ZonePosHot"] is not None
    }
    crowded = {
        name
        for name, (tier, low, high, rank) in spans.items()
        if any(
            other_tier == tier
            and other_rank != rank
            and other_low < high
            and low < other_high
            for other_tier, other_low, other_high, other_rank in spans.values()
        )
    }
    found = {}
    for name, (tier, low, high, rank) in spans.items():
        width = high - low
        found[name] = (
            1
            + sum(
                1
                for other in crowded
                if spans[other][0] == tier
                and (
                    spans[other][2] - spans[other][1] < width
                    or (
                        spans[other][2] - spans[other][1] == width
                        and spans[other][3] < rank
                    )
                )
            )
            if name in crowded
            else 1
        )
    return found


def point(row: dict, part: str, seq: int, zone, across: float, height: float) -> dict:
    return {
        "PlanetName": row["PlanetName"],
        "ShortlistRank": row["ShortlistRank"],
        "RangeHot": row["ZonePosHot"],
        "RangeCold": row["ZonePosCold"],
        "Part": part,
        "Seq": seq,
        "Point": row["ShortlistRank"] * 1000 + PART_BASE[part] + seq,
        "ZonePosition": zone,
        "X": across,
        "Y": height,
    }


def lane_offset(lane: int) -> int:
    """Lane 1 runs LANE_GAP outside the row, lane 2 LANE_GAP inside it, lane 3 twice LANE_GAP
    outside, and so on, so the row itself carries only the seats and their true places."""
    side = 1 if lane % 2 else -1
    return side * LANE_GAP * math.ceil(lane / 2)


def range_parts(row: dict, lane: int) -> list[dict]:
    """A range's points on its lane, about one each RANGE_PX of arc and at least two, from its hot
    end to its cold end, each held inside the zone; then the stem from the seat to the lane."""
    low, high = max(row["ZonePosHot"], 0), min(row["ZonePosCold"], 1)
    offset = lane_offset(lane)
    radius = row["RowRadius"] + offset
    steps = max(1, math.ceil(radius * math.pi * (high - low) / RANGE_PX))
    found = []
    for seq in range(steps + 1):
        zone = low + (high - low) * seq / steps
        found.append(point(row, "range", seq, zone, *place(radius, 180 * (1 - zone))))
    side = 1 if offset > 0 else -1
    for seq in range(1, math.ceil(abs(offset) / STEM_PX)):
        found.append(
            point(
                row,
                "stem",
                seq,
                None,
                *place(row["RowRadius"] + side * STEM_PX * seq, row["SeatAngle"]),
            )
        )
    return found


def end_parts(row: dict, lane: int | None) -> list[dict]:
    """Open ends: a hollow point where a range runs past a zone edge, on its lane at the
    protractor's base; for the seat whose starlight error is missing or given as 0, two on each
    side of it along its row."""
    if row["ZonePosHot"] is None:
        reach = SPREAD_PER_RADIUS * row["RadiusEarth"]
        return [
            point(
                row,
                "end",
                2 + step,
                None,
                *place(
                    row["RowRadius"],
                    row["SeatAngle"]
                    + (1 if step < 2 else -1)
                    * math.degrees(
                        (reach + OPEN_END_REACH[step % 2]) / row["RowRadius"]
                    ),
                ),
            )
            for step in range(OPEN_END_STEPS)
        ]
    radius = row["RowRadius"] + lane_offset(lane)
    found = []
    if row["ZonePosHot"] < 0:
        found.append(point(row, "end", 0, 0, -radius, 0))
    if row["ZonePosCold"] > 1:
        found.append(point(row, "end", 1, 1, radius, 0))
    return found


def true_parts(row: dict, per_radius: float) -> list[dict]:
    """Where the spread moved a seat by more than its radius plus MOVE_MARGIN: a dot on its row at
    its true angle, joined to the seat by a line of points along the row."""
    moved = row["RowRadius"] * math.radians(
        abs(row["SeatAngle"] - row["SeatTrueAngle"])
    )
    if moved <= per_radius * row["RadiusEarth"] + MOVE_MARGIN:
        return []
    steps = math.ceil(moved / JOIN_PX)
    turn = row["SeatTrueAngle"] - row["SeatAngle"]
    return [
        point(row, "true", 0, None, *place(row["RowRadius"], row["SeatTrueAngle"]))
    ] + [
        point(
            row,
            "join",
            seq,
            None,
            *place(row["RowRadius"], row["SeatAngle"] + turn * seq / steps),
        )
        for seq in range(1, steps)
    ]


def seat_range() -> list[dict]:
    """SeatRange's rows: each seat's range, stem and open ends, and the true place of each seat
    moved far enough to show, in Point order."""
    rows = seats()
    laned = lanes(rows)
    per_radius = px_per_radius(rows)
    found = []
    for row in rows:
        lane = laned.get(row["PlanetName"])
        if lane is not None:
            found += range_parts(row, lane)
        found += end_parts(row, lane)
        found += true_parts(row, per_radius)
    for entry in found:
        entry["Lane"] = laned.get(entry["PlanetName"], 1)
    return sorted(found, key=lambda entry: entry["Point"])


def layer_points(
    parts: tuple[str, ...], columns: tuple[str, ...], coloured: bool
) -> list[dict]:
    """A SeatRange layer's drawn points: SeatRange's columns the export groups by, where each
    point is drawn and, for the range layer, its colour."""
    drawn = [entry for entry in seat_range() if entry["Part"] in parts]
    points = {entry["Point"] for entry in drawn}
    return [
        {"Point": entry["Point"], "PlanetName": entry["PlanetName"]}
        | {name: entry[name] for name in columns}
        | {"across": entry["X"], "height": entry["Y"]}
        | ({"colour": part_colour(entry)} if coloured else {})
        | counted(len(drawn), points)
        for entry in drawn
    ]


def part_colour(entry: dict) -> str:
    """Grey for the join to a true place; else ink where the range crosses a zone edge."""
    if entry["Part"] == "join":
        return card_colour(EDGE_KEPT)
    return range_colour(entry["RangeHot"], entry["RangeCold"])


def shortlist_ranges() -> list[dict]:
    return layer_points(
        RANGE_PARTS,
        ("RangeHot", "RangeCold", "Lane", "Part", "ZonePosition"),
        True,
    )


def shortlist_open_end() -> list[dict]:
    return layer_points(("end",), ("Seq",), False)


def shortlist_true() -> list[dict]:
    return layer_points(("true",), (), False)


def sun_rows() -> list[dict]:
    sun = load("RefSolarSystem").set_index("PlanetName")
    return [
        {
            "SunOrder": order,
            "PlanetName": name,
            "RadiusEarth": sun.at[name, "RadiusEarth"],
            "ZonePosition": sun.at[name, "HZPosition"],
        }
        for order, name in enumerate(SUN_ORDER, start=1)
    ]


def shortlist_sun() -> list[dict]:
    largest = max(row["RadiusEarth"] for row in seats())
    drawn = []
    for row in sun_rows():
        inside = 0 <= row["ZonePosition"] <= 1
        across, height = (
            place(SUN_ROW, 180 * (1 - row["ZonePosition"])) if inside else (None, None)
        )
        area = (
            disc_area(row["RadiusEarth"], largest)
            if inside
            else disc_area(largest, largest)
        )
        drawn.append(
            {
                "SunOrder": row["SunOrder"],
                "PlanetName": row["PlanetName"],
                "across": across,
                "height": height,
                "area": area,
            }
        )
    shown = {row["PlanetName"] for row in drawn if row["across"] is not None}
    return [row | counted(len(shown), shown) for row in drawn]


def shortlist_sun_labels() -> list[dict]:
    """The Sun label layer: Earth's and Mars's names on the side of the disc away from the
    nearest seat label, under the disc from the disc's own point, or above it, the point raised by
    the disc, the gap, half the letters, the point's own radius and Desktop's drop to a 14 pt
    label."""
    radii = {row["PlanetName"]: row["RadiusEarth"] for row in sun_rows()}
    largest = max(row["RadiusEarth"] for row in seats())
    labels = [row for row in shortlist_labels() if row["step"] == 0]

    def label_height(row: dict) -> float | None:
        if row["height"] is None:
            return None
        nearest = min(
            labels,
            key=lambda label: (
                (label["across"] - row["across"]) ** 2
                + (label["middle"] - row["height"]) ** 2
            ),
        )
        if nearest["middle"] > row["height"]:
            return row["height"]
        return (
            row["height"]
            + 2 * LARGEST_PX / largest * radii[row["PlanetName"]]
            + SUN_LABEL_GAP
            + SUN_LABEL_HALF
            + SUN_LABEL_DROP
        )

    return [
        {
            "SunOrder": row["SunOrder"],
            "PlanetName": row["PlanetName"],
            "across": row["across"],
            "height": label_height(row),
            "area": row["area"],
            "points": row["points"],
            "plotted_rows": row["plotted_rows"],
            "distinct_details": row["distinct_details"],
        }
        for row in shortlist_sun()
    ]


def shortlist_ring() -> list[dict]:
    return [
        {
            "step": step,
            "state": state,
            "ring": row["PlanetName"],
            "across": row["SeatX"],
            "height": row["SeatY"],
            **counted(1, {row["PlanetName"]}),
        }
        for step, state, row in shown_states(seats())
    ]


def size_text(row: dict) -> str:
    if row["RadiusRangeKnown"] == 1:
        tail = f"{decimals(row['RadiusLo'], 2)} to {decimals(row['RadiusHi'], 2)}"
    elif row["RadiusSource"] == "Estimated" and row["MassType"] == MINIMUM_MASS:
        tail = "estimated from a minimum mass, so it may be larger"
    elif row["RadiusSource"] == "Estimated":
        tail = "estimated from its mass"
    else:
        tail = "range not recorded"
    return f"Size: {decimals(row['RadiusEarth'], 2)} × Earth, {tail}"


def starlight_text(row: dict) -> str:
    if row["StarlightRangeKnown"] == 1:
        tail = f"{decimals(row['StarlightLo'], 2)} to {decimals(row['StarlightHi'], 2)}"
    else:
        tail = (
            "error given as 0"
            if row["PlanetKey"] in starlight_zero_keys()
            else "error not recorded"
        )
    return f"Starlight: {decimals(row['Insolation'], 2)} × Earth's, {tail}"


def star_text(row: dict, sun: float) -> str:
    temperature = row["StarTempK"]
    word = next(
        (word for ceiling, word in STAR_WORDS if temperature < ceiling), HOTTER_STAR
    )
    return f"Star: {whole(temperature)} K, {word} (Sun {whole(sun)} K)"


def distance_text(row: dict) -> str:
    distance = row["DistanceLy"]
    shown = decimals(distance, 1) if distance < 10 else whole(distance)
    return f"Distance: {shown} light years"


def sun_temperature() -> float:
    sun = load("RefSolarSystem").set_index("PlanetName")
    return sun.at["Earth", "StarTempK"]


def panel_row(step: int, state: str, row: dict, sun: float) -> dict:
    pos = decimals(row["HZPosition"], 2)
    if row["ChanceInZone"] is None:
        missing = (
            "error given as 0"
            if row["PlanetKey"] in starlight_zero_keys()
            else "error not recorded"
        )
        zone = f"Zone: {missing}, at {pos} from hot"
    else:
        zone = f"Zone: {zone_chance_text(row)}, at {pos} from hot"
    rank = f"Rank {row['ShortlistRank']}"
    size = size_text(row)
    starlight = starlight_text(row)
    settle = f"Evidence needed: {lower_first(row['SettlingMeasurement'])}"
    return {
        "step": step,
        "state": state,
        "title": row["PlanetName"],
        "rank": rank,
        "size": size,
        "starlight": starlight,
        "star": star_text(row, sun),
        "distance": distance_text(row),
        "zone": zone,
        "settle": settle,
        "note": range_note(row),
        "alt": f"{rank}, {row['PlanetName']}. {size}. {starlight}. {zone}. {settle}",
    }


EMPTY_TIER, EMPTY_FLAG = "Observe now", "Size estimated"


def shortlist_panel() -> list[dict]:
    """The panel in each shown state, and blank with its note when a tier and a flag share no
    seat."""
    sun = sun_temperature()
    rows = seats()
    flagged = {
        name
        for row in seat_flags()
        if row["Flag"] == EMPTY_FLAG
        for name in row["names"].split(", ")
    }
    shared = [
        row
        for row in rows
        if row["ActionTier"] == EMPTY_TIER and row["PlanetName"] in flagged
    ]
    empty = {
        "step": 5,
        "state": f"tier {EMPTY_TIER} and flag {EMPTY_FLAG}",
        "title": shared[0]["PlanetName"] if shared else None,
        "rank": None if shared else EMPTY_NOTE,
        "size": None,
        "starlight": None,
        "star": None,
        "distance": None,
        "zone": None,
        "settle": None,
        "note": None,
        "alt": None if shared else f"{EMPTY_NOTE} (0 of {len(rows)})",
    }
    found = [
        panel_row(step, state, row, sun) for step, state, row in shown_states(rows)
    ]
    return sorted([*found, empty], key=lambda row: row["step"])


def shortlist_definition_text() -> str:
    return (
        f"Earth-like here: {decimals(ROCKY_MIN, 1)} to {decimals(ROCKY_MAX, 1)} × "
        "Earth's size, starlight between its own star's two zone edges (Kopparapu 2014), "
        f"star {whole(STAR_TEMP[0])} to {whole(STAR_TEMP[1])} K."
    )


def shortlist_definition() -> list[dict]:
    return [{"definition": shortlist_definition_text()}]


def shortlist_hero() -> list[dict]:
    return [{"ready": sum(row["ActionTier"] == READY_TIER for row in seats())}]


def tier_seats() -> dict[str, int]:
    rows = seats()
    return {
        tier: sum(row["ActionTier"] == tier for row in rows)
        for tier in sorted(TIER_ORDER, key=TIER_ORDER.__getitem__)
    }


def shortlist_tier_bar() -> list[dict]:
    return [
        {
            "ActionTierOrder": TIER_ORDER[tier],
            "ActionTier": tier,
            "seats": count,
            "colour": card_colour(TIER_COLOUR[tier]),
        }
        for tier, count in tier_seats().items()
        if count
    ]


def shortlist_tier_reasons() -> list[dict]:
    return [{REASON_COLUMNS[tier]: reason for tier, reason in TIER_REASONS.items()}]


def flag_title() -> str:
    return f"What is estimated or missing for the {len(seats())}"


def flag_note(flags: list[dict]) -> str:
    sizes = next(row for row in flags if row["Flag"] == FLAGS[1])
    return (
        f"{sizes['from_minimum_mass']} of the {sizes['planets']} sizes from a minimum "
        "mass, so they may be larger"
    )


def shortlist_flag_bar() -> list[dict]:
    flags = seat_flags()
    mark = next(row["ZoneFlag"] for row in seats() if row["ZoneFlag"])
    title, note = flag_title(), flag_note(flags)
    return [
        {
            "FlagOrder": row["FlagOrder"],
            "Flag": row["Flag"],
            "planets": row["planets"],
            "label": f"{row['planets']}{f' {mark}' if row['Flag'] == FLAG_STATE else ''}",
            "title": title,
            "note": note,
        }
        for row in flags
    ]


def venus_note() -> str:
    position = next(
        row["ZonePosition"] for row in sun_rows() if row["PlanetName"] == "Venus"
    )
    sign = MINUS if position < 0 else ""
    return f"Venus is off the hot edge, at {sign}{decimals(abs(position), 2)}"


def shortlist_venus_note() -> list[dict]:
    return [{"note": venus_note()}]


def alt_seats(rows: list[dict]) -> str:
    places = {row["PlanetName"]: row["ZonePosition"] for row in sun_rows()}
    ready = sum(row["ActionTier"] == READY_TIER for row in rows)
    return (
        f"{len(rows)} seats by place in their own star's zone, hot edge left, rows by "
        f"action tier; {ready} ready to observe now on the inner row; seat 1, "
        f"{rows[0]['PlanetName']}, at {decimals(rows[0]['HZPosition'], 2)}; Earth at "
        f"{decimals(places['Earth'], 2)}, Mars at {decimals(places['Mars'], 2)}"
    )


def shortlist_alt() -> list[dict]:
    rows = seats()
    counts = tier_seats()
    flags = shortlist_flag_bar()
    ready = [row["PlanetName"] for row in rows if row["ActionTier"] == READY_TIER]
    panel = shortlist_panel()[0]
    tiers = {
        ALT_TIERS[tier]: f"{tier}, {counts[tier]} seats: {reason}"
        for tier, reason in TIER_REASONS.items()
    }
    return alt_rows(
        {
            "Alt Flag Bar": f"{flags[0]['title']}: "
            + ", ".join(f"{row['Flag']} {row['planets']}" for row in flags)
            + f"; {flags[0]['note']}",
            "Alt Seat Panel": f"{panel['rank']}, {panel['title']}. {panel['size']}. "
            f"{panel['starlight']}. {panel['zone']}. {panel['settle']}",
            "Alt Seats": alt_seats(rows),
            "Alt Shortlist Definition": shortlist_definition_text(),
            "Alt Shortlist Hero": f"{len(ready)} of the {len(rows)} are ready to observe "
            f"now: {', '.join(ready)}",
            "Alt Tier List": "Candidates by action tier: "
            + ", ".join(f"{tier} {count}" for tier, count in counts.items() if count),
            "Alt Venus Note": venus_note(),
            **tiers,
        }
    )


def range_note(row: dict) -> str | None:
    """The panel's note under the bars: how the size was estimated when no range was measured,
    and that the starlight error is missing or given as 0 when it is."""
    size = None
    if row["RadiusRangeKnown"] != 1:
        if row["RadiusSource"] == "Estimated" and row["MassType"] == MINIMUM_MASS:
            size = "Size from minimum mass; may be larger"
        elif row["RadiusSource"] == "Estimated":
            size = "Size estimated from its mass"
        else:
            size = "Size range not recorded"
    starlight = (
        None
        if row["StarlightRangeKnown"] == 1
        else (
            "Starlight error given as 0"
            if row["PlanetKey"] in starlight_zero_keys()
            else "Starlight error not recorded"
        )
    )
    return "; ".join(note for note in (size, starlight) if note) or None


BARS = {
    "Size": ("RadiusEarth", "RadiusLo", "RadiusHi", "RadiusRangeKnown"),
    "Starlight": ("Insolation", "StarlightLo", "StarlightHi", "StarlightRangeKnown"),
}


def bar_row(step: int, state: str, bar: str, row: dict | None) -> dict:
    value, low, high, known = BARS[bar]
    ranged = row is not None and row[known] == 1
    return {
        "bar": bar,
        "step": step,
        "state": state,
        "planet": row and row["PlanetName"],
        "value": row and row[value],
        "low": row[low] if ranged else None,
        "high": row[high] if ranged else None,
        "anchor": EARTH_BAR_ANCHOR if row else None,
        "label": decimals(row[value], 2) if row else None,
        "measure": "Alt Seat Earth Bars",
        "alt_text": f"{row['PlanetName']} against Earth at 1. {size_text(row)}. "
        f"{starlight_text(row)}."
        if row
        else "Size and starlight bars: blank, no planet is picked; Earth sits at 1 on both",
    }


def shortlist_earth_bars() -> list[dict]:
    """The panel's two bars, size and starlight on the Earth = 1 scale, in each state the panel
    shows: each bar's length, its whisker's ends when the range is known, and the chart's alt
    text."""
    rows = seats()
    empty = next(row for row in shortlist_panel() if row["step"] == 5)
    shown = next((row for row in rows if row["PlanetName"] == empty["title"]), None)
    states = [*shown_states(rows), (5, empty["state"], shown)]
    return sorted(
        (bar_row(step, state, bar, row) for step, state, row in states for bar in BARS),
        key=lambda row: (row["step"], row["bar"]),
    )


def shortlist_earth_bar_labels() -> list[dict]:
    """Default-state Earth bar value labels for page-text accounting."""
    return [
        {"bar": row["bar"], "label": row["label"]}
        for row in shortlist_earth_bars()
        if row["step"] == 0
    ]


SHOWING_ALT = "Alt Shortlist Showing"


def showing_row(step: int, in_view: int, *parts: str | None) -> dict:
    picked = " · ".join(part for part in parts if part)
    noun = "candidate" if in_view == 1 else "candidates"
    return {
        "step": step,
        "showing": f"Showing: {picked}" if picked else None,
        "measure": SHOWING_ALT,
        "alt_text": f"Showing line: {picked}, {in_view} {noun} in view"
        if picked
        else f"Showing line: blank, nothing picked, all {in_view} candidates in view",
    }


def shortlist_showing() -> list[dict]:
    """The Showing line with nothing picked, after a click on each tier, each flag and each
    seat, after the drill, after a tier with a flag, and after the drill with a tier or a flag:
    the tier, the flag and the planet, joined by a middle dot, and the seats left in view (the
    drill keeps every seat)."""
    rows = seats()
    tiers = sorted({(row["ActionTierOrder"], row["ActionTier"]) for row in rows})
    flags = [(row["FlagOrder"], row["Flag"]) for row in seat_flags()]
    named = {row["Flag"]: set(row["names"].split(", ")) for row in seat_flags()}
    in_tier = {
        tier: {row["PlanetName"] for row in rows if row["ActionTier"] == tier}
        for _, tier in tiers
    }
    return [
        showing_row(0, len(rows)),
        *(showing_row(100 + order, len(in_tier[tier]), tier) for order, tier in tiers),
        *(showing_row(200 + order, len(named[flag]), flag) for order, flag in flags),
        *(
            showing_row(300 + row["ShortlistRank"], 1, row["PlanetName"])
            for row in rows
        ),
        showing_row(400, len(rows), DRILLED),
        *(
            showing_row(
                500 + 10 * tier_order + flag_order,
                len(in_tier[tier] & named[flag]),
                tier,
                flag,
            )
            for tier_order, tier in tiers
            for flag_order, flag in flags
        ),
        *(
            showing_row(600 + order, len(in_tier[tier]), tier, DRILLED)
            for order, tier in tiers
        ),
        *(
            showing_row(700 + order, len(named[flag]), flag, DRILLED)
            for order, flag in flags
        ),
    ]


def shortlist_showing_text() -> list[dict]:
    return [
        {key: row[key] for key in ("step", "showing")} for row in shortlist_showing()
    ]


def shortlist_showing_alt() -> list[dict]:
    return [
        {key: row[key] for key in ("step", "measure", "alt_text")}
        for row in shortlist_showing()
    ]


def tradeoff_note(rows: list[dict]) -> str:
    nearest_measured = min(
        row["DistanceLy"] for row in rows if row["RadiusSource"] == "Measured"
    )
    nearest_estimated = sum(
        1
        for row in rows
        if row["DistanceLy"] < nearest_measured and row["RadiusSource"] == "Estimated"
    )
    return (
        f"Nearest {nearest_estimated} have estimated sizes · "
        "large: Observe now, small: Hold"
    )


def venus_similarity() -> float:
    sun = load("RefSolarSystem").set_index("PlanetName")
    return float(sun.at["Venus", "EarthSimilarity"])


def table_star_text(temperature: float) -> str:
    return next(
        (word for ceiling, word in TABLE_STAR_WORDS if temperature < ceiling),
        TABLE_HOTTER_STAR,
    )


def shortlist_ranked_table() -> list[dict]:
    """The 21 candidates in the ranked table, with verdict, text colour, size, zone and star."""
    return [
        {
            "ShortlistRank": row["ShortlistRank"],
            "PlanetName": row["PlanetName"],
            "FlaggedName": row["FlaggedName"],
            "rank_text": str(row["ShortlistRank"]),
            "verdict": verdict_text(row),
            "verdict_colour": card_colour(VERDICT_TEXT_COLOUR[row["ActionTier"]]),
            "similarity": row["EarthSimilarity"],
            "size_range": size_range_text(row),
            "zone_pos": row["HZPosition"],
            "zone_chance": zone_chance_text(row),
            "light_years": half_up(Decimal(repr(float(row["DistanceLy"])))),
            "star": table_star_text(row["StarTempK"]),
        }
        for row in seats()
    ]


def shortlist_tradeoff() -> list[dict]:
    """Earth similarity against distance in light years for all 21 candidates on SeatPoint."""
    rows = seats()
    venus = venus_similarity()
    note = tradeoff_note(rows)
    return [
        {
            "ShortlistRank": row["ShortlistRank"],
            "PlanetName": row["PlanetName"],
            "ActionTier": row["ActionTier"],
            "distance_ly": row["DistanceLy"],
            "similarity": row["EarthSimilarity"],
            "colour": card_colour(TIER_COLOUR[row["ActionTier"]]),
            "marker_size": TIER_SIZE[row["ActionTier"]],
            "venus_similarity": venus,
            "scatter_note": note,
            **counted(len(rows), {item["PlanetName"] for item in rows}),
        }
        for row in rows
    ]


def shortlist_the_ask() -> list[dict]:
    return [{"the_ask": the_ask()[0]["ask"]}]


def shortlist_redesign_alt() -> list[dict]:
    """Alt text measures for the redesigned Shortlist visuals."""
    rows = seats()
    ready = sum(row["ActionTier"] == READY_TIER for row in rows)
    venus = venus_similarity()
    note = tradeoff_note(rows)
    first_three = ", ".join(
        f"{row['ShortlistRank']} {row['PlanetName']} ({fixed(row['EarthSimilarity'])})"
        for row in rows[:3]
    )
    return alt_rows(
        {
            "Alt Shortlist Table": (
                f"Ranked table showing {len(rows)} of {len(rows)} candidates "
                f"({ready} Observe now): {first_three}."
            ),
            "Alt Tradeoff Scatter": (
                f"Scatter of Earth similarity against log distance for {len(rows)} "
                f"candidates, with Venus marked at {fixed(venus)}. {note}; "
                f"{ready} are ready to observe now."
            ),
            "Alt Tradeoff Scatter Note": note,
            "Alt The Ask": f"The ask: {the_ask()[0]['ask']}",
        }
    )
