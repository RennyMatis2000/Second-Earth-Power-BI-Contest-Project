"""Recount every registered number from the starter CSVs with pandas.

Run `uv run python checks/recount.py` to rewrite checks/recount-results.json.
The CSV folder defaults to data/starter/earth2_csv; set SECOND_EARTH_STARTER_DIR to use another.
"""

import hashlib
import importlib
import json
import math
import os
from collections import Counter
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import NormalDist
from typing import NamedTuple

import pandas as pd
from write_results import registry_entries

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "checks"
RECOUNT_RESULTS = CHECKS / "recount-results.json"
PAGE_RECOUNTS = ("recount_census", "recount_shortlist", "recount_three_tests")
ROLES = ROOT / "theme" / "roles.json"
MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
STARTER_TABLES = ("DimDiscovery", "DimStar", "DimYear", "FactPlanet", "RefSolarSystem")
ROCKY_MIN, ROCKY_MAX = 0.5, 1.6
TIER_ORDER = {
    "Observe now": 1,
    "Re-measure first": 2,
    "Measure size first": 3,
    "Hold": 4,
}
TIER_SYMBOL = {
    "Observe now": "◉",
    "Re-measure first": "●",
    "Measure size first": "◌",
    "Hold": "⊘",
}
ZONE_BANDS = ((0.9, "very likely"), (0.67, "likely"), (0.33, "about even"))
ADDED_COLUMNS = (
    "RadiusLo",
    "RadiusHi",
    "StarlightLo",
    "StarlightHi",
    "RadiusRangeKnown",
    "StarlightRangeKnown",
    "ChanceRocky",
    "ChanceInZone",
    "ZonePosHot",
    "ZonePosCold",
    "ActionTier",
    "ActionTierOrder",
    "TierReason",
    "SettlingMeasurement",
    "ShortlistRank",
    "ZoneFlag",
    "RankedName",
    "Transits",
    "ZoneChanceBand",
    "FlaggedName",
)
SEAT_COLUMNS = ("SeatRowRadius", "SeatTrueAngle", "SeatAngle")
ALONE_STEP, MEASURED_STEP, DEFAULT_STEP = (
    "One score alone",
    "Measured sizes only",
    "Certainty check",
)
RANK_STEPS = (ALONE_STEP, MEASURED_STEP, DEFAULT_STEP)
EXPORT_STEPS = tuple(sorted(RANK_STEPS))
DIMMED_BASE = 100
TOP_WINDOW = 5
COUNT_WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}
RANGE_BAR_WIDTH, CARD_BAR_WIDTH, BAR_HEIGHT, BAR_PAD = 720, 300, 20, 6
ROCKY_PLACES = (
    f"inside the rocky limits {ROCKY_MIN} to {ROCKY_MAX}",
    f"crossing both rocky limits {ROCKY_MIN} and {ROCKY_MAX}",
    f"crossing the lower rocky limit {ROCKY_MIN}",
    f"crossing the upper rocky limit {ROCKY_MAX}",
)
ZONE_PLACES = (
    "inside the zone",
    "crossing both zone edges",
    "crossing the hot edge",
    "crossing the cold edge",
)
MISSING_NOUNS = {
    "Radius estimated from mass": ("size", "sizes"),
    "Mass estimated from radius": ("mass", "masses"),
    "Mass only a minimum, M sin i": ("minimum mass", "minimum masses"),
    "Mass only an upper limit": ("upper-limit mass", "upper-limit masses"),
    "Zone edges extrapolated": ("extrapolated zone", "extrapolated zones"),
    "Starlight error given as 0": (
        "starlight error given as 0",
        "starlight errors given as 0",
    ),
}
FILE_STATE_FIELDS = (
    "title",
    "star_line",
    "verdict",
    "reason",
    "size",
    "chance_rocky",
    "chance_zone",
    "testable",
    "settling",
    "size_bar",
    "zone_bar",
)
FILE_STATES = (
    ("card-toi-700-d", "card TOI-700 d", "TOI-700 d"),
    ("card-kepler-1649-c", "card Kepler-1649 c", "Kepler-1649 c"),
    ("card-trappist-1-e", "card TRAPPIST-1 e", "TRAPPIST-1 e ◇"),
    ("card-kepler-1652-b", "card Kepler-1652 b", "Kepler-1652 b"),
)
MISSING_REASONS = (
    (
        "Radius estimated from mass",
        lambda planet: planet["RadiusSource"] == "Estimated",
    ),
    (
        "Starlight error given as 0",
        lambda planet: is_starlight_zero_error(planet),
    ),
    ("Mass only a minimum, M sin i", lambda planet: planet["MassType"] == "Msini"),
    (
        "Mass estimated from radius",
        lambda planet: planet["MassType"] == "M-R relationship",
    ),
    ("Mass only an upper limit", lambda planet: planet["MassSource"] == "Upper limit"),
    (
        "Zone edges extrapolated",
        lambda planet: planet["HZModelRange"] == "Extrapolated",
    ),
)
HEADLINE_TAIL = "could be Earth-like."
CENSUS_TITLE = "Find Us a Second Earth"
CENSUS_METHOD_LINE = (
    f"Rocky-sized: {ROCKY_MIN} to {ROCKY_MAX} Earth radii · in the zone: its star's "
    "habitable zone (Kopparapu 2014)"
)
STAR_TEMP_RANGE_K = (2300, 7500)
STAR_TEMP = (2300, 7500)
SANITY_PLANETS = ("Earth", "Venus")
TOP_PICK_RANK = 3
CERTAINTY_FLAGS = {
    "HZCertainty": "Entirely in zone",
    "RockyCertainty": "Entirely rocky size",
    "RadiusSource": "Measured",
}


class Definition(NamedTuple):
    order: int
    name: str
    header: str
    by_tier: bool
    drops_disputed: bool = False
    needs_flags: bool = False
    drops_extrapolated: bool = False


DEFINITIONS = (
    Definition(1, "Action tiers", "Action tiers", by_tier=True),
    Definition(
        2,
        "Tiers without disputed",
        "Tiers, confirmed only",
        by_tier=True,
        drops_disputed=True,
    ),
    Definition(
        3,
        "Certainty flags",
        "Catalogue flags, measured",
        by_tier=False,
        needs_flags=True,
    ),
    Definition(
        4,
        "Flags without ◇",
        "Same, not extrapolated",
        by_tier=False,
        needs_flags=True,
        drops_extrapolated=True,
    ),
    Definition(5, "Earth Similarity alone", "Earth Similarity alone", by_tier=False),
)
FIRST_MARK = "● "
SHARED_MARK = "="
ASSUMPTIONS = (
    (
        "The chance in the zone treats each catalogue error as the typical spread "
        "around the best estimate."
    ),
    (
        "Errors are independent, zone edges are exact, and a measured radius means "
        "the planet transits."
    ),
)
TIER_RULES = {
    "Hold": "astronomers dispute that the planet exists.",
    "Measure size first": "its radius is estimated from its mass, so it is not known to transit.",
    "Re-measure first": "its starlight range crosses a zone edge, its radius range crosses "
    f"{ROCKY_MIN} or {ROCKY_MAX}, or its starlight error is missing or given as 0.",
    "Observe now": "everything else, a measured size whose whole range is rocky and in zone.",
}
MISSING_LABELS = {
    "Radius estimated from mass": "radii estimated from mass",
    "Mass only a minimum, M sin i": "masses only minimums",
    "Mass estimated from radius": "masses estimated from radius",
    "Mass only an upper limit": "masses only upper limits",
    "Zone edges extrapolated": "zones extrapolated",
    "Starlight error given as 0": "starlight error given as 0",
}
STARLIGHT_ZERO = "starlight error given as 0"
STARLIGHT_UNRECORDED = "starlight error not recorded"
NAVIGATOR_ALT = (
    "Page navigator: a link to each of the report's three pages, The Census, "
    "The Shortlist and The method, with the current page filled in ink"
)


def starter_dir() -> Path:
    return Path(
        os.environ.get(
            "SECOND_EARTH_STARTER_DIR", ROOT / "data" / "starter" / "earth2_csv"
        )
    )


def starter_csvs() -> list[Path]:
    return [starter_dir() / f"{table}.csv" for table in STARTER_TABLES]


def starter_present() -> bool:
    return all(path.is_file() for path in starter_csvs())


def csv_hash() -> str:
    digest = hashlib.sha256()
    for path in starter_csvs():
        digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def load(table: str) -> pd.DataFrame:
    """Read a starter CSV as the model does: only an empty cell is missing, so text such as "None" stays text, and a number Power Query cannot parse, such as inf, is missing."""
    frame = pd.read_csv(
        starter_dir() / f"{table}.csv", keep_default_na=False, na_values=[""]
    )
    return frame.replace([math.inf, -math.inf], math.nan)


def earth_similarity(radius: pd.Series, starlight: pd.Series) -> pd.Series:
    size = ((radius - 1) / (radius + 1)) ** 2
    light = ((starlight - 1) / (starlight + 1)) ** 2
    return 1 - (0.5 * (size + light)) ** 0.5


def planet_count() -> list[dict]:
    return [{"planets": len(load("FactPlanet"))}]


def audit_rows() -> list[dict]:
    return [{table: len(load(table)) for table in STARTER_TABLES}]


def audit_esi() -> list[dict]:
    planets = load("FactPlanet")
    scored = planets[planets["EarthSimilarity"].notna()].sort_values("PlanetKey")
    esi = earth_similarity(scored["RadiusEarth"], scored["Insolation"])
    return [
        {"key": int(key), "esi": float(value)}
        for key, value in zip(scored["PlanetKey"], esi, strict=True)
    ]


def known(value) -> bool:
    return not pd.isna(value)


def is_starlight_zero_error(planet: dict | pd.Series) -> bool:
    return (
        known(planet["InsolationLower"])
        and known(planet["InsolationUpper"])
        and (planet["InsolationLower"] == 0 or planet["InsolationUpper"] == 0)
    )


def starlight_zero_keys() -> set[int]:
    return {
        int(planet["PlanetKey"])
        for planet in baseline_planets()
        if is_starlight_zero_error(planet)
    }


def half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def chance_below(limit: float, best: float, err_low: float, err_high: float) -> float:
    phi = NormalDist().cdf
    if limit <= best:
        return 2 * err_low / (err_low + err_high) * phi((limit - best) / err_low)
    return 1 - 2 * err_high / (err_low + err_high) * (
        1 - phi((limit - best) / err_high)
    )


def chance_between(low: float, high: float, best: float, errors: tuple) -> float:
    err_low, err_high = abs(errors[0]), errors[1]
    return chance_below(high, best, err_low, err_high) - chance_below(
        low, best, err_low, err_high
    )


def zone_band(chance: float | None, starlight_zero: bool = False) -> str:
    if chance is None:
        return "error given as 0" if starlight_zero else "error not recorded"
    return next((word for floor, word in ZONE_BANDS if chance >= floor), "unlikely")


def verdict(planet: dict, reasons: list[str], starlight: bool, radius: bool) -> tuple:
    if planet["IsControversial"]:
        return (
            "Hold",
            "Astronomers question whether the planet exists",
            "Confirmation it exists",
        )
    if planet["RadiusSource"] == "Estimated":
        return (
            "Measure size first",
            "Size estimated from mass, not known to transit",
            "Measured radius",
        )
    if reasons:
        joined = " and ".join(reasons)
        settling = " and ".join(
            name
            for name, fires in (("starlight", starlight), ("radius", radius))
            if fires
        )
        return (
            "Re-measure first",
            joined[:1].upper() + joined[1:],
            settling[:1].upper() + settling[1:],
        )
    return (
        "Observe now",
        "Measured size and starlight stay Earth-like across their whole range",
        "None before observing",
    )


def candidate(planet: dict) -> dict:
    radius, starlight = planet["RadiusEarth"], planet["Insolation"]
    hot_edge, cold_edge = planet["HZInnerFlux"], planet["HZOuterFlux"]
    radius_errors = (planet["RadiusEarthLower"], planet["RadiusEarthUpper"])
    starlight_errors = (planet["InsolationLower"], planet["InsolationUpper"])
    zero_error = is_starlight_zero_error(planet)
    radius_lo = radius_hi = starlight_lo = starlight_hi = None
    if all(known(error) for error in radius_errors):
        radius_lo = radius - abs(radius_errors[0])
        radius_hi = radius + radius_errors[1]
    if all(known(error) and error != 0 for error in starlight_errors):
        starlight_lo = starlight - abs(starlight_errors[0])
        starlight_hi = starlight + starlight_errors[1]
    radius_known = (
        planet["RadiusSource"] != "Estimated"
        and radius_lo is not None
        and radius_lo != radius
        and radius_hi != radius
    )
    starlight_known = (
        starlight_lo is not None
        and starlight_lo != starlight
        and starlight_hi != starlight
    )
    zone_known = starlight_known and known(hot_edge) and known(cold_edge)
    chance_rocky = (
        chance_between(ROCKY_MIN, ROCKY_MAX, radius, radius_errors)
        if radius_known
        else None
    )
    chance_in_zone = (
        chance_between(cold_edge, hot_edge, starlight, starlight_errors)
        if zone_known
        else None
    )
    zone_scale = math.log(cold_edge / hot_edge)
    zone_hot = (
        math.log(starlight_hi / hot_edge) / zone_scale if starlight_known else None
    )
    zone_cold = (
        math.log(starlight_lo / hot_edge) / zone_scale if starlight_known else None
    )
    crosses_hot = starlight_known and zone_hot < 0
    crosses_cold = starlight_known and zone_cold > 1
    crosses_min = radius_known and radius_lo < ROCKY_MIN < radius_hi
    crosses_max = radius_known and radius_lo < ROCKY_MAX < radius_hi
    reasons = [
        text
        for fires, text in (
            (crosses_hot, "starlight range crosses the hot edge"),
            (crosses_cold, "starlight range crosses the cold edge"),
            (
                not starlight_known,
                "starlight error given as 0"
                if zero_error
                else "starlight error not recorded",
            ),
            (crosses_min, f"radius range crosses {ROCKY_MIN}"),
            (crosses_max, f"radius range crosses {ROCKY_MAX}"),
            (not radius_known, "radius error not recorded"),
        )
        if fires
    ]
    tier, reason, settling = verdict(
        planet,
        reasons,
        starlight=not starlight_known or crosses_hot or crosses_cold,
        radius=not radius_known or crosses_min or crosses_max,
    )
    return {
        "PlanetKey": int(planet["PlanetKey"]),
        "PlanetName": planet["PlanetName"],
        "RadiusEarth": radius,
        "HZPosition": planet["HZPosition"],
        "StarName": planet["StarName"],
        "EarthSimilarity": planet["EarthSimilarity"],
        "DistanceLy": planet["DistanceLy"],
        "RadiusSource": planet["RadiusSource"],
        "ZonePosition": math.log(starlight / hot_edge) / zone_scale,
        "RadiusLo": radius_lo,
        "RadiusHi": radius_hi,
        "StarlightLo": starlight_lo,
        "StarlightHi": starlight_hi,
        "RadiusRangeKnown": int(radius_known),
        "StarlightRangeKnown": int(starlight_known),
        "ChanceRocky": chance_rocky,
        "ChanceInZone": chance_in_zone,
        "ZonePosHot": zone_hot,
        "ZonePosCold": zone_cold,
        "ActionTier": tier,
        "ActionTierOrder": TIER_ORDER[tier],
        "TierReason": reason,
        "SettlingMeasurement": settling,
        "ZoneFlag": "◇" if planet["HZModelRange"] == "Extrapolated" else None,
        "Transits": "yes" if planet["RadiusSource"] == "Measured" else "unknown",
        "ZoneChanceBand": zone_band(chance_in_zone, zero_error),
        "IsControversial": bool(planet["IsControversial"]),
        "InsolationSource": planet["InsolationSource"],
        "SpectralClass": planet["SpectralClass"],
        "StarTempK": planet["StarTempK"],
        "HZModelRange": planet["HZModelRange"],
    }


def baseline_planets() -> list[dict]:
    planets = load("FactPlanet").merge(
        load("DimStar"), on="StarKey", how="left", suffixes=("", " (star)")
    )
    return planets[planets["IsBaselineCandidate"]].to_dict("records")


def candidates() -> list[dict]:
    rows = sorted(
        map(candidate, baseline_planets()),
        key=lambda row: (
            row["ActionTierOrder"],
            -row["EarthSimilarity"],
            row["PlanetName"],
        ),
    )
    for rank, row in enumerate(rows, start=1):
        flag = f" {row['ZoneFlag']}" if row["ZoneFlag"] else ""
        row["ShortlistRank"] = rank
        row["RankedName"] = f"{rank}  {row['PlanetName']}{flag}"
        row["FlaggedName"] = f"{row['PlanetName']}{flag}"
    return rows


def percent_text(chance: float) -> str:
    """A chance as the model formats it: a whole percentage, or >99% when it rounds to 1."""
    percent = half_up(Decimal(repr(float(chance))) * 100)
    return ">99%" if percent >= 100 else f"{percent}%"


def zone_chance_text(row: dict) -> str:
    chance = row["ChanceInZone"]
    if chance is None:
        return row["ZoneChanceBand"]
    return f"{row['ZoneChanceBand']}, {percent_text(chance)}"


def tier_counts() -> list[dict]:
    counts = Counter(row["ActionTier"] for row in candidates())
    return [
        {
            "ActionTierOrder": TIER_ORDER[tier],
            "ActionTier": tier,
            "symbol": TIER_SYMBOL[tier],
            "planets": counts[tier],
        }
        for tier in sorted(counts, key=TIER_ORDER.__getitem__)
    ]


def candidate_columns() -> list[dict]:
    return [
        {
            "PlanetName": row["PlanetName"],
            "RadiusSource": row["RadiusSource"],
            **{name: row[name] for name in ADDED_COLUMNS},
        }
        for row in candidates()
    ]


def columns_outside_baseline() -> list[dict]:
    return [{name: 0 for name in ADDED_COLUMNS + SEAT_COLUMNS}]


def fixed(value: float) -> str:
    return str(
        Decimal(repr(float(value))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    )


def whole(value: float) -> str:
    return f"{half_up(Decimal(repr(float(value)))):,}"


def decimals(value: float, places: int) -> str:
    return str(
        Decimal(repr(float(value))).quantize(
            Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP
        )
    )


def chance_text(chance: float | None) -> str:
    if chance is None:
        return "range unknown"
    return f"{zone_band(chance)}, {percent_text(chance)}"


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def card_colour(name: str) -> str:
    """A role's hex from theme/roles.json, as the Planet card's bars draw it."""
    return json.loads(ROLES.read_text(encoding="utf-8"))["roles"][name]


def card_range_colour(row: dict) -> str:
    """The Planet card's zone bar colour: grey when the starlight range is unknown, ink
    otherwise."""
    if row["StarlightRangeKnown"] != 1:
        return card_colour("grey")
    return card_colour("ink")


def step_ranks(rows: list[dict], step: str) -> dict[int, int | None]:
    """Each candidate's Step Rank under a step of the rank-by switch, by PlanetKey: Earth Similarity from highest over the 21 or over the measured sizes, ties sharing a rank and the next skipped, or ShortlistRank; None for a row the step dims."""
    if step == DEFAULT_STEP:
        return {row["PlanetKey"]: row["ShortlistRank"] for row in rows}
    pool = [
        row
        for row in rows
        if step != MEASURED_STEP or row["RadiusSource"] == "Measured"
    ]
    keys = {row["PlanetKey"] for row in pool}
    return {
        row["PlanetKey"]: 1
        + sum(other["EarthSimilarity"] > row["EarthSimilarity"] for other in pool)
        if row["PlanetKey"] in keys
        else None
        for row in rows
    }


def ranked_rows(step: str) -> list[dict]:
    """The ranked table's rows under a step in the order it sorts them, each candidate with its Step Rank, its # text and the Shortlist Order it sorts on."""
    rows = candidates()
    ranks = step_ranks(rows, step)
    alone = step_ranks(rows, ALONE_STEP)
    pool = [row for row in rows if ranks[row["PlanetKey"]] is not None]
    placed = []
    for row in rows:
        rank = ranks[row["PlanetKey"]]
        shared = (
            step != DEFAULT_STEP
            and sum(
                other["EarthSimilarity"] == row["EarthSimilarity"] for other in pool
            )
            > 1
        )
        base = DIMMED_BASE + alone[row["PlanetKey"]] if rank is None else rank
        placed.append(
            {
                **row,
                "StepRank": rank,
                "RankText": None if rank is None else f"{rank}{'=' if shared else ''}",
                "Order": base + row["ShortlistRank"] / 100,
            }
        )
    return sorted(placed, key=lambda row: row["Order"])


def leader(step: str) -> dict:
    return min(
        (row for row in ranked_rows(step) if row["StepRank"] == 1),
        key=lambda row: row["ShortlistRank"],
    )


def crossed_edge(row: dict) -> str | None:
    if row["StarlightRangeKnown"] != 1:
        return None
    hot, cold = row["ZonePosHot"] < 0, row["ZonePosCold"] > 1
    if hot and cold:
        return "both edges"
    return "hot edge" if hot else "cold edge" if cold else None


def svg_number(value: float) -> str:
    """An SVG coordinate as DAX's FORMAT "0.0" writes it: the double read to 15 significant digits first, so 56.24999999999999 from float subtraction rounds to 56.3 as it does in DAX."""
    return decimals(float(f"{value:.15g}"), 1)


def svg_colour(hexcode: str) -> str:
    return hexcode.replace("#", "%23")


def svg_image(width: int, body: str) -> str:
    return (
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' "
        f"width='{width}' height='{BAR_HEIGHT}' viewBox='0 0 {width} {BAR_HEIGHT}'>"
        f"{body}</svg>"
    )


def svg_band(start: float, end: float) -> str:
    """The zone fill from start to end with a tick at each, as the Planet card's two bars draw them."""
    fill, tick = svg_colour(card_colour("ghost")), svg_colour(card_colour("ink"))
    return (
        f"<rect x='{svg_number(start)}' y='3' width='{svg_number(end - start)}' "
        f"height='14' fill='{fill}'/>"
        + "".join(
            f"<rect x='{svg_number(edge - 1)}' y='0' width='2' height='20' fill='{tick}'/>"
            for edge in (start, end)
        )
    )


def svg_bar(start: float, width: float, colour: str) -> str:
    return (
        f"<rect x='{svg_number(start)}' y='6' width='{svg_number(width)}' height='8' "
        f"rx='2' fill='{svg_colour(colour)}'/>"
    )


def svg_line(start: float, width: float, colour: str) -> str:
    """A range's whole span as a thin line, under its bar when the range crosses a limit."""
    return (
        f"<rect x='{svg_number(start)}' y='9' width='{svg_number(width)}' height='2' "
        f"fill='{svg_colour(colour)}'/>"
    )


def svg_notch(edge: float) -> str:
    """An ink notch over a limit's tick, marking a limit the range crosses."""
    return (
        f"<path d='M{svg_number(edge - 4)} 0 L{svg_number(edge + 4)} 0 "
        f"L{svg_number(edge)} 6 Z' fill='{svg_colour(card_colour('ink'))}'/>"
    )


def svg_dot(centre: float, colour: str) -> str:
    return (
        f"<circle cx='{svg_number(centre)}' cy='10' r='4' fill='{svg_colour(colour)}'/>"
    )


def svg_ring(centre: float, colour: str) -> str:
    return (
        f"<circle cx='{svg_number(centre)}' cy='10' r='4' fill='none' "
        f"stroke='{svg_colour(colour)}' stroke-width='2'/>"
    )


def bar_domain(rows: list[dict]) -> tuple[float, float]:
    """The range bar's x domain: the lowest ZonePosHot (or 0) to the highest ZonePosCold (or 1) of the candidates with a known starlight range."""
    known = [row for row in rows if row["StarlightRangeKnown"] == 1]
    return (
        min(0, min(row["ZonePosHot"] for row in known)),
        max(1, max(row["ZonePosCold"] for row in known)),
    )


def range_bar(row: dict, colour: str, domain: tuple, width: int) -> str:
    """The Planet card's zone bar for one row: the zone from 0 to 1, and the starlight range as a bar over its part inside the zone, with a thin line over its whole span and a notch over each edge it crosses, or a hollow ring at the zone position when the range is unknown."""
    low, high = domain
    scale = (width - 2 * BAR_PAD) / (high - low)
    hot_edge = BAR_PAD - low * scale
    cold_edge = BAR_PAD + (1 - low) * scale
    if row["StarlightRangeKnown"] == 1:
        hot, cold = row["ZonePosHot"], row["ZonePosCold"]
        hot_x = BAR_PAD + (hot - low) * scale
        cold_x = BAR_PAD + (cold - low) * scale
        inner_hot_x = BAR_PAD + (max(hot, 0) - low) * scale
        inner_cold_x = BAR_PAD + (min(cold, 1) - low) * scale
        mark = ""
        if hot < 0 or cold > 1:
            mark += svg_line(hot_x, cold_x - hot_x, colour)
        if inner_cold_x > inner_hot_x:
            mark += svg_bar(inner_hot_x, inner_cold_x - inner_hot_x, colour)
        if hot < 0:
            mark += svg_notch(hot_edge)
        if cold > 1:
            mark += svg_notch(cold_edge)
    else:
        mark = svg_ring(BAR_PAD + (row["HZPosition"] - low) * scale, colour)
    return svg_image(width, svg_band(hot_edge, cold_edge) + mark)


def size_bar(row: dict, rows: list[dict]) -> str:
    """The Planet card's size bar: the rocky limits as the zone fill, Earth as a ring at 1, and the radius range as an ink bar over its part inside the limits, with a thin line over its whole span and a notch over each limit it crosses, or a grey dot when it has no range."""
    bounds = [
        (other["RadiusLo"], other["RadiusHi"])
        if other["RadiusRangeKnown"] == 1
        else (other["RadiusEarth"], other["RadiusEarth"])
        for other in rows
    ]
    low = min(ROCKY_MIN, min(bound[0] for bound in bounds))
    high = max(ROCKY_MAX, max(bound[1] for bound in bounds))
    scale = (CARD_BAR_WIDTH - 2 * BAR_PAD) / (high - low)
    known = row["RadiusRangeKnown"] == 1
    if known:
        lo, hi, ink = row["RadiusLo"], row["RadiusHi"], card_colour("ink")
        inner_lo, inner_hi = max(lo, ROCKY_MIN), min(hi, ROCKY_MAX)
        mark = ""
        if lo < ROCKY_MIN or hi > ROCKY_MAX:
            mark += svg_line(BAR_PAD + (lo - low) * scale, (hi - lo) * scale, ink)
        if inner_hi > inner_lo:
            mark += svg_bar(
                BAR_PAD + (inner_lo - low) * scale, (inner_hi - inner_lo) * scale, ink
            )
        if lo < ROCKY_MIN:
            mark += svg_notch(BAR_PAD + (ROCKY_MIN - low) * scale)
        if hi > ROCKY_MAX:
            mark += svg_notch(BAR_PAD + (ROCKY_MAX - low) * scale)
    else:
        mark = svg_dot(
            BAR_PAD + (row["RadiusEarth"] - low) * scale, card_colour("grey")
        )
    earth = (
        f"<circle cx='{svg_number(BAR_PAD + (1 - low) * scale)}' cy='10' r='6' "
        f"fill='none' stroke='{svg_colour(card_colour('ink'))}' stroke-width='2'/>"
    )
    band = svg_band(
        BAR_PAD + (ROCKY_MIN - low) * scale, BAR_PAD + (ROCKY_MAX - low) * scale
    )
    return svg_image(CARD_BAR_WIDTH, band + mark + earth)


def verdict_text(row: dict) -> str:
    return f"{TIER_SYMBOL[row['ActionTier']]} {row['ActionTier']}"


def size_range_text(row: dict) -> str:
    if row["RadiusSource"] != "Measured":
        return "estimated"
    if row["RadiusRangeKnown"] != 1:
        return decimals(row["RadiusEarth"], 2)
    return f"{decimals(row['RadiusLo'], 2)} to {decimals(row['RadiusHi'], 2)}"


def limit_place(low: float, high: float, limits: tuple, words: tuple) -> str:
    inside, both, below, above = words
    if limits[0] <= low and high <= limits[1]:
        return inside
    if low < limits[0] and high > limits[1]:
        return both
    return below if low < limits[0] else above


def planet_card(row: dict, rows: list[dict]) -> dict:
    """Every Planet card measure for one candidate of rows, as the card shows it when its row is hovered."""
    title, flag, tier = row["PlanetName"], row["ZoneFlag"], row["ActionTier"]
    verdict = verdict_text(row)
    star_line = (
        f"Orbits {row['StarName']}, a class {row['SpectralClass']} star of "
        f"{whole(row['StarTempK'])} K, {whole(row['DistanceLy'])} light years away"
        + (f"; {flag} zone edges extrapolated" if flag else "")
    )
    chance_rocky = chance_text(row["ChanceRocky"])
    chance_zone = zone_chance_text(row)
    evidence_needed = lower_first(row["SettlingMeasurement"])
    if row["RadiusRangeKnown"] == 1:
        place = limit_place(
            row["RadiusLo"], row["RadiusHi"], (ROCKY_MIN, ROCKY_MAX), ROCKY_PLACES
        )
        size = (
            f"{decimals(row['RadiusLo'], 2)} to {decimals(row['RadiusHi'], 2)} "
            f"Earth radii, {place}"
        )
    else:
        unknown = (
            "range unknown"
            if row["RadiusSource"] == "Measured"
            else "estimated from mass, range unknown"
        )
        size = f"{decimals(row['RadiusEarth'], 2)} Earth radii, {unknown}"
    if row["StarlightRangeKnown"] == 1:
        place = limit_place(row["ZonePosHot"], row["ZonePosCold"], (0, 1), ZONE_PLACES)
        zone = (
            f"{decimals(row['ZonePosHot'], 2)} to {decimals(row['ZonePosCold'], 2)} "
            f"of its zone, {place}"
        )
    else:
        zero_error = row["PlanetKey"] in starlight_zero_keys()
        tail = "error given as 0" if zero_error else "error not recorded"
        zone = f"zone position {decimals(row['HZPosition'], 2)}, {tail}"
    placed = next(
        other
        for other in ranked_rows(DEFAULT_STEP)
        if other["PlanetKey"] == row["PlanetKey"]
    )
    return {
        "title": title,
        "star_line": star_line,
        "verdict": verdict,
        "reason": row["TierReason"],
        "size": size_range_text(row),
        "chance_rocky": chance_rocky,
        "chance_zone": chance_zone,
        "testable": "The telescope can test it: yes, it transits"
        if row["Transits"] == "yes"
        else "Unknown: no transit seen, size estimated from mass",
        "settling": f"{verdict}. Evidence needed: {evidence_needed}",
        "size_bar": size_bar(row, rows),
        "zone_bar": range_bar(
            placed,
            card_range_colour(placed),
            bar_domain(rows),
            CARD_BAR_WIDTH,
        ),
        "alt_title": f"{title} ranks {row['ShortlistRank']} of {len(rows)}: {tier}, "
        f"{lower_first(row['TierReason'])}. {star_line}.",
        "alt_size": f"{title}'s size: {size}; Earth is 1. Rocky-sized: {chance_rocky}.",
        "alt_zone": f"{title}'s starlight: {zone}, where 0 is the hot edge and 1 the "
        f"cold edge. In its zone: {chance_zone}.",
        "alt_testable": f"Verdict: {tier}. Evidence needed: {evidence_needed}.",
    }


def file_all() -> list[dict]:
    rows = candidates()
    return [
        {
            "hovered": row["FlaggedName"],
            "transits": row["Transits"],
            "rank": row["ShortlistRank"],
            "count": 1,
            "key": row["PlanetKey"],
            **planet_card(row, rows),
        }
        for row in rows
    ]


def file_states() -> list[dict]:
    """The Planet card for each hovered row of FILE_STATES."""
    rows = candidates()
    found = []
    for step, (_, scenario, name) in enumerate(FILE_STATES, start=1):
        row = next(row for row in rows if row["FlaggedName"] == name)
        card = planet_card(row, rows)
        found.append(
            {
                "step": step,
                "state": scenario,
                "count": 1,
                "key": row["PlanetKey"],
                **{field: card[field] for field in FILE_STATE_FIELDS},
            }
        )
    return found


def short_found(row: pd.Series) -> str:
    method, year = row["DiscoveryMethod"], row["DiscoveryYear"]
    if pd.isna(method) and pd.isna(year):
        return "Method and year not recorded"
    if pd.isna(method):
        return f"In {int(year)}, method not recorded"
    if pd.isna(year):
        return f"By {method.lower()}, year not recorded"
    return f"By {method.lower()} in {int(year)}"


def short_size(row: pd.Series) -> str:
    radius = row["RadiusEarth"]
    if pd.isna(radius):
        return "No radius recorded"
    shown = f"{decimals(radius, 2)} Earth radii"
    if row["RadiusSource"] == "Lower limit":
        return f"At least {shown}"
    if row["RadiusSource"] == "Estimated":
        return f"{shown}, estimated from mass"
    return shown


def short_starlight(row: pd.Series) -> str:
    starlight = row["Insolation"]
    if pd.isna(starlight):
        return "No starlight recorded"
    if starlight >= 10:
        shown = whole(starlight)
    elif starlight >= 1:
        shown = decimals(starlight, 1)
    elif Decimal(decimals(starlight, 2)) >= Decimal("0.01"):
        shown = decimals(starlight, 2)
    else:
        shown = "Under 0.01"
    return f"{shown} times Earth's"


def short_zone(row: pd.Series) -> str:
    if pd.isna(row["HZPosition"]):
        return "Not placed: no zone position recorded"
    return {
        "Too hot": "Too hot for its star's zone",
        "In zone": "In its star's zone",
        "Too cold": "Too cold for its star's zone",
    }.get(row["HZStatus"], "Zone status not recorded")


SHORT_FACTS = (
    ("Found", "Found", short_found),
    ("Size", "Size", short_size),
    ("Starlight", "Starlight", short_starlight),
    ("Zone", "Habitable zone", short_zone),
)


def planet_card_short_facts() -> list[dict]:
    """Each short-card fact the Planet card shows over every planet, as a hover filters one
    planet name: per measure, each distinct text with the lowest planet key that shows it and how
    many planets show it. The 21 show the full card, so every fact is blank for them."""
    discovery = load("DimDiscovery")[["DiscoveryKey", "DiscoveryMethod"]]
    frame = load("FactPlanet").merge(
        discovery, on="DiscoveryKey", how="left", validate="many_to_one"
    )
    short = ~frame["IsBaselineCandidate"].astype(bool)
    texts: dict[str, list[str]] = {}
    for fact, heading, shown in SHORT_FACTS:
        values = [shown(row) for _, row in frame.iterrows()]
        texts[f"File Short {fact} Heading"] = [heading] * len(frame)
        texts[f"File Short {fact}"] = values
        texts[f"Alt File Short {fact}"] = [
            f"{heading}: {lower_first(value)}" for value in values
        ]
    rows = []
    for measure in sorted(texts):
        groups: dict[str | None, list[int]] = {}
        for key, text, is_short in zip(
            frame["PlanetKey"], texts[measure], short, strict=True
        ):
            groups.setdefault(text if is_short else None, []).append(int(key))
        rows += sorted(
            (
                {
                    "measure": measure,
                    "text": text,
                    "first_key": min(keys),
                    "planets": len(keys),
                }
                for text, keys in groups.items()
            ),
            key=lambda row: row["first_key"],
        )
    return rows


def missing_counts() -> list[dict]:
    planets = baseline_planets()
    rows = []
    for order, (reason, applies) in enumerate(MISSING_REASONS, start=1):
        count = sum(1 for planet in planets if applies(planet))
        rows.append(
            {
                "ReasonOrder": order,
                "Reason": reason,
                "planets": count,
                "planets_with_one_selected": count,
            }
        )
    return rows


def missing_line() -> list[dict]:
    counts = {row["Reason"]: row["planets"] for row in missing_counts()}
    parts = [
        f"{counts[reason]} {one if counts[reason] == 1 else many}"
        for reason, (one, many) in MISSING_NOUNS.items()
    ]
    return [{"line": " · ".join(parts) + ". " + data_line()[0]["data_line"]}]


def nearest_text(first: dict, tied: list[dict]) -> str:
    """Which planets of the tier sit at its nearest distance: the first planet itself, one
    other planet, the planets of one star, or the planets of several stars by name."""
    if len(tied) == 1:
        [nearest] = tied
        if nearest is first:
            return "it is also the nearest"
        return f"{nearest['PlanetName']} is nearest"
    stars = {row["StarName"] for row in tied}
    if len(stars) == 1:
        return f"the {stars.pop()} planets are nearest"
    return " and ".join(row["PlanetName"] for row in tied) + " are nearest"


def the_ask() -> list[dict]:
    rows = candidates()
    first = rows[0]
    observe = [row for row in rows if row["ActionTier"] == "Observe now"]
    count = COUNT_WORDS.get(len(observe), str(len(observe))).lower()
    nearest = min(row["DistanceLy"] for row in observe)
    tied = [row for row in observe if row["DistanceLy"] == nearest]
    known = [row for row in rows if row["StarlightRangeKnown"] == 1]
    room = max(min(row["ZonePosHot"], 1 - row["ZonePosCold"]) for row in known)
    roomiest = min(
        (
            row
            for row in known
            if min(row["ZonePosHot"], 1 - row["ZonePosCold"]) == room
        ),
        key=lambda row: row["ShortlistRank"],
    )
    room_text = (
        "It also sits" if roomiest is first else f"{roomiest['PlanetName']} sits"
    )
    return [
        {
            "ask": f"observe {first['PlanetName']} first. Of the {count}, "
            f"{nearest_text(first, tied)}, at {whole(nearest)} light years. "
            f"{room_text} furthest from both zone edges."
        }
    ]


def headline_parts(step: str) -> tuple[str, str, str]:
    """The headline's lead, key name and tail under a step."""
    key = leader(step)["PlanetName"]
    if step == ALONE_STEP:
        return f"{step} puts ", key, " first"
    if step == MEASURED_STEP:
        still = key == leader(ALONE_STEP)["PlanetName"]
        return f"{step}: ", key, " still leads" if still else " leads"
    return "Observe ", key, " first"


def story_alone(rows: list[dict], edge: str | None) -> str:
    crossing = (
        "crosses both of the zone's edges"
        if edge == "both edges"
        else f"crosses the zone's {edge}"
    )
    starlight = (
        "Its starlight range sits inside its zone."
        if edge is None
        else f"Its starlight range {crossing}."
    )
    estimated = sum(
        row["StepRank"] <= TOP_WINDOW and row["RadiusSource"] != "Measured"
        for row in rows
    )
    window = COUNT_WORDS[TOP_WINDOW].lower()
    if estimated == 0:
        sizes = f"All of the top {window} have measured sizes."
    elif estimated == 1:
        sizes = f"One of the top {window} has a size never measured."
    else:
        count = COUNT_WORDS.get(estimated, str(estimated))
        sizes = f"{count} of the top {window} have sizes never measured."
    return f"{starlight} {sizes}"


def story_measured(rows: list[dict], first: dict, edge: str | None) -> str:
    estimated = sum(row["RadiusSource"] != "Measured" for row in rows)
    name = first["PlanetName"]
    if edge is None:
        where = "sits inside its zone."
    else:
        still = "still " if name == leader(ALONE_STEP)["PlanetName"] else ""
        crosses = (
            "crosses both edges." if edge == "both edges" else f"crosses the {edge}."
        )
        where = still + crosses
    return f"The {estimated} estimated sizes are dimmed. {name}'s range {where}"


def story_certainty(first: dict) -> str:
    ranks = definition_ranks().set_index("PlanetName").loc[first["PlanetName"]]
    firsts = sum(ranks[definition.order] == 1 for definition in DEFINITIONS)
    inside = (
        first["RadiusSource"] == "Measured"
        and first["RadiusRangeKnown"] == 1
        and first["RadiusLo"] >= ROCKY_MIN
        and first["RadiusHi"] <= ROCKY_MAX
        and first["StarlightRangeKnown"] == 1
        and first["ZonePosHot"] >= 0
        and first["ZonePosCold"] <= 1
    )
    limits = (
        "Its measured size and starlight range both sit inside the Earth-like limits."
        if inside
        else "Its size or starlight range reaches past the Earth-like limits."
    )
    return f"First under {firsts} of the {len(DEFINITIONS)} rankings tested. {limits}"


def shortlist_story(step: str) -> str:
    rows = ranked_rows(step)
    first = leader(step)
    edge = crossed_edge(first)
    if step == ALONE_STEP:
        return story_alone(rows, edge)
    if step == MEASURED_STEP:
        return story_measured(rows, first, edge)
    return story_certainty(first)


def shortlist_headline() -> list[dict]:
    found = []
    for step in EXPORT_STEPS:
        lead, key, tail = headline_parts(step)
        found.append(
            {
                "Step": step,
                "lead": lead,
                "key": key,
                "tail": tail,
                "headline": lead + key + tail,
                "story": shortlist_story(step),
            }
        )
    return found


def shortlist_table() -> list[dict]:
    return [
        {
            "Step": step,
            "FlaggedName": row["FlaggedName"],
            "Transits": row["Transits"],
            "order": row["Order"],
            "rank_text": row["RankText"],
            "verdict": verdict_text(row),
            "earth_similarity": row["EarthSimilarity"],
            "size": size_range_text(row),
            "in_zone": zone_chance_text(row),
            "light_years": half_up(Decimal(repr(float(row["DistanceLy"])))),
        }
        for step in EXPORT_STEPS
        for row in ranked_rows(step)
    ]


def alt_rows(texts: dict[str, str]) -> list[dict]:
    return [
        {"measure": measure, "alt_text": text}
        for measure, text in sorted(texts.items())
    ]


def alt_ranked_table(step: str) -> str:
    rows = ranked_rows(step)
    first = ", ".join(f"{row['RankText']} {row['PlanetName']}" for row in rows[:3])
    crossing = sum(crossed_edge(row) is not None for row in rows)
    dimmed = sum(row["RankText"] is None for row in rows)
    return (
        f"Table of the {len(rows)} candidates under {step}, first {first}. "
        f"{crossing} ranges cross a zone edge, in amber"
        + (f"; {dimmed} estimated sizes are dimmed, last" if dimmed else "")
        + ". Bars: each range on its zone, hot edge left."
    )


def alt_shortlist_headline(step: str) -> str:
    similarity = leader(step)["EarthSimilarity"]
    return (
        "".join(headline_parts(step))
        + f" (Earth similarity {fixed(similarity)}). {shortlist_story(step)}"
    )


def shortlist_alt_text() -> list[dict]:
    """Every alt text on the Shortlist under each step of the rank-by switch."""
    line = missing_line()[0]["line"]
    ask = the_ask()[0]["ask"]
    steps = ", ".join(RANK_STEPS)
    return [
        {"Step": step, **row}
        for step in EXPORT_STEPS
        for row in alt_rows(
            {
                "Alt Missing Line": f"Estimated or missing: {line}",
                "Alt Page Navigator": NAVIGATOR_ALT,
                "Alt Rank By Switch": f"Rank-by switch with {len(RANK_STEPS)} buttons, "
                f"{steps}; {step} is selected and orders the table",
                "Alt Ranked Table": alt_ranked_table(step),
                "Alt Shortlist Headline": alt_shortlist_headline(step),
                "Alt The Ask": f"The ask: {ask}",
            }
        )
    ]


def method_alt_text() -> list[dict]:
    return alt_rows(
        {
            "Alt Assumptions Text": alt_assumptions(),
            "Alt Evidence Band": alt_evidence_band(),
            "Alt Evidence Data Line": data_line()[0]["data_line"],
            "Alt Missing Bars": alt_missing_bars(),
            "Alt Page Navigator": NAVIGATOR_ALT,
            "Alt Radius": radius_range_alt()[0]["alt"],
            "Alt Top Picks": alt_top_picks(),
            "Alt Zone Chart": alt_zone_chart(),
            "Alt Zone Position": zone_position_alt()[0]["alt"],
        }
    )


def percent(part, total) -> str:
    share = Decimal(int(part)) * 100 / Decimal(int(total))
    return f"{share.quantize(Decimal(1), ROUND_HALF_UP)}%"


def method_group(method: str) -> str:
    return {"Transit": "Transit", "Radial Velocity": "Radial velocity"}.get(
        method, "Other methods"
    )


def planets() -> pd.DataFrame:
    discovery = load("DimDiscovery")[["DiscoveryKey", "DiscoveryMethod"]]
    stars = load("DimStar")[["StarKey", "StarTempK"]]
    frame = (
        load("FactPlanet")
        .merge(discovery, on="DiscoveryKey", how="left")
        .merge(stars, on="StarKey", how="left")
    )
    frame["MethodGroup"] = frame["DiscoveryMethod"].map(
        method_group, na_action="ignore"
    )
    return frame


def funnel_masks(frame: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series]:
    low, high = STAR_TEMP_RANGE_K
    rocky = frame["SizeClass"] == "Rocky"
    in_zone = rocky & (frame["HZStatus"] == "In zone")
    kept = in_zone & frame["StarTempK"].between(low, high)
    return rocky, in_zone, kept


def plotted_points(frame: pd.DataFrame) -> pd.DataFrame:
    points = (
        frame.groupby("PlanetName")[["OrbitalPeriodDays", "RadiusEarth"]]
        .sum(min_count=1)
        .dropna()
        .reset_index()
    )
    planet = frame[["PlanetName", "PlanetKey", "MethodGroup", "IsBaselineCandidate"]]
    return points.merge(planet, on="PlanetName", how="left", validate="one_to_one")


def census_headline_parts(frame: pd.DataFrame) -> tuple[str, str, str]:
    both = funnel_masks(frame)[2].sum()
    return f"{whole(len(frame))} planets found.", whole(both), HEADLINE_TAIL


def headline(frame: pd.DataFrame) -> str:
    return " ".join(census_headline_parts(frame))


def story_text(frame: pd.DataFrame) -> str:
    both = funnel_masks(frame)[2].sum()
    return (
        f"About 1 in {whole(len(frame) / both)} is rocky-sized and sits in its own "
        "star's habitable zone."
    )


def transit_story_text(frame: pd.DataFrame) -> str:
    kept = funnel_masks(frame)[2].sum()
    transit = (frame["MethodGroup"] == "Transit").sum()
    return (
        f"Of {whole(len(frame))} planets found so far, {percent(transit, len(frame))} "
        "were found by transit, which favours big planets close to their star, so only "
        f"{whole(kept)} are rocky-sized and in their star's habitable zone."
    )


def dropped_reasons(frame: pd.DataFrame) -> dict[str, int]:
    rocky, in_zone, kept = funnel_masks(frame)
    size, zone = frame["SizeClass"], frame["HZStatus"]
    return {
        "not rocky-sized": int((~size.isin(["Rocky", "Unknown"])).sum()),
        "size unknown": int((size == "Unknown").sum()),
        "too hot": int((rocky & (zone == "Too hot")).sum()),
        "too cold": int((rocky & (zone == "Too cold")).sum()),
        "zone unknown": int((rocky & (zone == "Unknown")).sum()),
        "star out of range": int((in_zone & ~kept).sum()),
    }


def dropped_text(frame: pd.DataFrame) -> str:
    reasons = dropped_reasons(frame)
    kept = int(funnel_masks(frame)[2].sum())
    dropped = sum(reasons.values())
    verb = "make" if dropped + kept == len(frame) else "do not make"
    listed = ", ".join(f"{whole(count)} {reason}" for reason, count in reasons.items())
    return (
        f"Dropped: {listed}. {whole(dropped)} dropped plus {whole(kept)} kept "
        f"{verb} {whole(len(frame))}."
    )


def not_plotted_period_radius(frame: pd.DataFrame) -> str:
    no_period = frame["OrbitalPeriodDays"].isna()
    no_radius = frame["RadiusEarth"].isna()
    counts = [
        int((no_period & ~no_radius).sum()),
        int((~no_period & no_radius).sum()),
        int((no_period & no_radius).sum()),
    ]
    if not sum(counts):
        return "none"
    return (
        f"{whole(counts[0])} with no period, {whole(counts[1])} with no radius, "
        f"{whole(counts[2])} with neither, {whole(sum(counts))} in all"
    )


def not_plotted_discoveries(frame: pd.DataFrame) -> str:
    no_year = ~frame["DiscoveryYear"].isin(set(load("DimYear")["Year"]))
    no_method = ~no_year & frame["MethodGroup"].isna()
    if not (no_year | no_method).any():
        return "none"
    return (
        f"{whole(no_year.sum())} with no year, {whole(no_method.sum())} with no method"
    )


def card_numbers(frame: pd.DataFrame) -> dict[str, int]:
    rocky, _, kept = funnel_masks(frame)
    return {
        "found": len(frame),
        "rocky_sized": int(rocky.sum()),
        "in_zone": int((frame["HZStatus"] == "In zone").sum()),
        "both": int(kept.sum()),
    }


def check_sanity() -> None:
    frame = planets()
    kept = int(funnel_masks(frame)[2].sum())
    dropped = sum(dropped_reasons(frame).values())
    if dropped + kept != len(frame):
        raise AssertionError(
            f"the funnel's dropped reasons ({dropped}) plus the kept ({kept}) "
            f"make {dropped + kept}, not the {len(frame)} planets"
        )


def census_transit_story() -> list[dict]:
    return [{"text": transit_story_text(planets())}]


def census_data_line() -> list[dict]:
    [line] = data_line()
    return [line | {"method_line": CENSUS_METHOD_LINE}]


def census_not_plotted() -> list[dict]:
    frame = planets()
    return [
        {
            "period_radius": not_plotted_period_radius(frame),
            "discoveries": not_plotted_discoveries(frame),
        }
    ]


def census_dropped() -> list[dict]:
    return [{"text": dropped_text(planets())}]


def alt_discoveries(frame: pd.DataFrame) -> str:
    groups = frame["MethodGroup"].value_counts()
    transit = frame[frame["MethodGroup"] == "Transit"]
    text = (
        f"Transit found {whole(groups.get('Transit', 0))} of the {whole(len(frame))} "
        f"planets discovered from {frame['DiscoveryYear'].min()} to "
        f"{frame['DiscoveryYear'].max()} "
        f"({percent(groups.get('Transit', 0), len(frame))}), radial velocity "
        f"{whole(groups.get('Radial velocity', 0))} and other methods "
        f"{whole(groups.get('Other methods', 0))}."
    )
    chart = " Stacked columns of each year's discoveries by method."
    if transit.empty:
        return text + chart
    by_year = (
        transit.groupby("DiscoveryYear")
        .size()
        .reindex(load("DimYear")["Year"], fill_value=0)
    )
    busiest = int(by_year.max())
    busiest_year = int(by_year[by_year == busiest].index.min())
    return (
        f"{text} Transit's busiest year was {busiest_year}, with {whole(busiest)}."
        + chart
    )


def alt_period_radius(frame: pd.DataFrame) -> str:
    points = plotted_points(frame)
    transit = (points["MethodGroup"] == "Transit").sum()
    candidates = points["IsBaselineCandidate"].sum()
    return (
        f"Of the {whole(len(points))} plotted planets, {whole(transit)} found by "
        f"transit, the {whole(candidates)} candidates are drawn on top in accent. "
        "Scatter of orbital period against radius on log scales, Earth marked; "
        f"{whole(len(frame) - len(points))} not plotted."
    )


def alt_funnel(frame: pd.DataFrame) -> str:
    low, high = STAR_TEMP_RANGE_K
    _, in_zone, _ = funnel_masks(frame)
    numbers = card_numbers(frame)
    return (
        f"{whole(numbers['found'])} planets found: {whole(numbers['rocky_sized'])} "
        f"are rocky-sized, {whole(in_zone.sum())} of those lie in their zone "
        f"({whole(numbers['in_zone'])} in zone at any size) and "
        f"{whole(numbers['both'])} of those have a star of {whole(low)} to "
        f"{whole(high)} K. Card of four counts from all planets to the shortlist."
    )


def census_alt_text() -> list[dict]:
    frame = planets()
    [line] = census_data_line()
    return alt_rows(
        {
            "Alt Census Data Line": f"{line['data_line']} {line['method_line']}.",
            "Alt Census Headline": f"{headline(frame)} {story_text(frame)} Title band "
            f"of {CENSUS_TITLE}.",
            "Alt Discoveries": alt_discoveries(frame),
            "Alt Funnel": alt_funnel(frame),
            "Alt Page Navigator": NAVIGATOR_ALT,
            "Alt Period Radius": alt_period_radius(frame),
        }
    )


def definition_ranks() -> pd.DataFrame:
    """One row per candidate in shortlist order, with its rank under each definition (missing when left out); ties share the lower rank."""
    flags = load("FactPlanet")[["PlanetName", "IsControversial", *CERTAINTY_FLAGS]]
    rows = pd.DataFrame(candidates()).drop(columns=["RadiusSource", "IsControversial"])
    rows = rows.merge(flags, on="PlanetName", how="left", validate="one_to_one")
    flagged = pd.concat(
        [rows[column] == value for column, value in CERTAINTY_FLAGS.items()], axis=1
    ).all(axis=1)
    for definition in DEFINITIONS:
        members = pd.Series(True, index=rows.index)
        if definition.drops_disputed:
            members &= ~rows["IsControversial"].astype(bool)
        if definition.needs_flags:
            members &= flagged
        if definition.drops_extrapolated:
            members &= rows["ZoneFlag"].isna()
        key = rows["ShortlistRank"] if definition.by_tier else rows["EarthSimilarity"]
        rows[definition.order] = key[members].rank(
            method="min", ascending=definition.by_tier
        )
    return rows


def top_pick_ranks() -> pd.DataFrame:
    rows = definition_ranks()
    best = rows[[definition.order for definition in DEFINITIONS]].min(axis=1)
    return rows[best <= TOP_PICK_RANK]


def rank_text(rank: float, sharing: float) -> str:
    if pd.isna(rank):
        return "out"
    first = FIRST_MARK if rank == 1 else ""
    shared = SHARED_MARK if sharing > 1 else ""
    return f"{first}{int(rank)}{shared}"


def rank_cells(rows: pd.DataFrame) -> pd.DataFrame:
    """Each candidate's matrix cell under each definition: its rank, led by the marker at 1 and followed by = when another candidate has the same rank, or out."""
    cells = pd.DataFrame(index=rows.index)
    for definition in DEFINITIONS:
        ranks = rows[definition.order]
        sharing = ranks.map(ranks.value_counts())
        cells[definition.order] = [
            rank_text(rank, count) for rank, count in zip(ranks, sharing, strict=True)
        ]
    return cells


def rankings_led(rows: pd.DataFrame) -> int:
    first = rows.iloc[0]
    return sum(first[definition.order] == 1 for definition in DEFINITIONS)


def evidence_story() -> str:
    rows = candidates()
    crossing = sum(crosses_zone_edge(row) for row in rows)
    estimated = [row for row in rows if row["RadiusSource"] == "Estimated"]
    top_two = sum(row["ActionTierOrder"] <= 2 for row in estimated)
    reach = (
        "none reaches"
        if not top_two
        else f"{top_two} {'reaches' if top_two == 1 else 'reach'}"
    )
    return (
        f"{crossing} {'range crosses' if crossing == 1 else 'ranges cross'} a zone "
        f"edge. {len(estimated)} {'size was' if len(estimated) == 1 else 'sizes were'} "
        f"only estimated, and {reach} the top two tiers."
    )


def evidence_band() -> list[dict]:
    rows = definition_ranks()
    pick = rows.iloc[0]["PlanetName"]
    rest = (
        f"comes first under {rankings_led(rows)} of the {len(DEFINITIONS)} "
        "rankings tested"
    )
    return [
        {
            "pick": pick,
            "rest": rest,
            "headline": f"{pick} {rest}",
            "story": evidence_story(),
        }
    ]


def alt_evidence_band() -> str:
    [band] = evidence_band()
    return f"{band['headline']}. {band['story']}"


def definition_text() -> list[dict]:
    sentences = (
        (
            f"Earth-like means a best-estimate radius of {ROCKY_MIN} to {ROCKY_MAX} Earth radii, "
            "best-estimate starlight inside the star's own habitable zone (Kopparapu 2014) "
            f"and a star of {STAR_TEMP[0]:,} to {STAR_TEMP[1]:,} K, which gives "
            f"{len(candidates())} candidates."
        ),
        "Each candidate takes the first of these tiers whose rule it meets.",
        *(f"{TIER_SYMBOL[tier]} {tier}: {rule}" for tier, rule in TIER_RULES.items()),
        "The shortlist ranks by tier, then by Earth Similarity from highest, then by name.",
    )
    return [{"text": " ".join(sentences)}]


def alt_assumptions() -> str:
    rows = candidates()
    transiting = sum(row["Transits"] == "yes" for row in rows)
    return (
        f"{' '.join(ASSUMPTIONS)} By that last assumption, {transiting} of the "
        f"{len(rows)} candidates can be tested."
    )


def alt_top_picks() -> str:
    picks = top_pick_ranks()
    cells = rank_cells(definition_ranks())
    ranks = "; ".join(
        f"{row['PlanetName']} "
        + ", ".join(
            cells.at[index, definition.order].removeprefix(FIRST_MARK)
            for definition in DEFINITIONS
        )
        for index, row in picks.iterrows()
    )
    return (
        f"Ranks of {len(picks)} top picks under {len(DEFINITIONS)} rankings, "
        f"left to right: {ranks}."
    )


def named(rows: list[dict]) -> str:
    return f" ({', '.join(row['PlanetName'] for row in rows)})" if rows else ""


def range_counts(
    total: int, ranges: str, crossing: list[dict], limit: str, unknown: list[dict]
) -> str:
    verb = "crosses" if len(crossing) == 1 else "cross"
    state = "is" if len(unknown) == 1 else "are"
    return (
        f"{len(crossing)} of the {total} candidates' {ranges} ranges {verb} "
        f"{limit}{named(crossing)} and {len(unknown)} {state} unknown{named(unknown)}."
    )


def crosses_zone_edge(row: dict) -> bool:
    return bool(row["StarlightRangeKnown"]) and (
        row["ZonePosHot"] < 0 or row["ZonePosCold"] > 1
    )


def zone_label(row: dict, first: bool) -> str | None:
    if first and row["ChanceInZone"] is not None:
        share = half_up(Decimal(repr(float(row["ChanceInZone"]))) * 100)
        chance = ">99%" if share >= 100 else f"{share}%"
        hot, cold = row["ZonePosHot"], 1 - row["ZonePosCold"]
        spare = Decimal(repr(float(min(hot, cold) * 100))).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        return f"{chance} likely inside · {spare}% of the zone's width to spare"
    if not row["StarlightRangeKnown"]:
        return (
            STARLIGHT_ZERO
            if row["PlanetKey"] in starlight_zero_keys()
            else STARLIGHT_UNRECORDED
        )
    return None


def alt_zone_chart() -> str:
    rows = candidates()
    zero_keys = starlight_zero_keys()
    crossing = [row["PlanetName"] for row in rows if crosses_zone_edge(row)]
    unknown = [row for row in rows if not row["StarlightRangeKnown"]]
    zero_err = [row["PlanetName"] for row in unknown if row["PlanetKey"] in zero_keys]
    blank_err = [
        row["PlanetName"] for row in unknown if row["PlanetKey"] not in zero_keys
    ]
    label = zone_label(rows[0], first=True) or ""
    zero_part = f"{', '.join(zero_err)}: {STARLIGHT_ZERO}. " if zero_err else ""
    blank_part = (
        f"{', '.join(blank_err)}: {STARLIGHT_UNRECORDED}. " if blank_err else ""
    )
    return (
        f"{len(crossing)} of {len(rows)} starlight ranges cross a zone edge "
        f"({', '.join(crossing)}). {zero_part}{blank_part}"
        f"{rows[0]['PlanetName']}: {label.split(' · ')[0]}."
    )


def missing_bars() -> list[dict]:
    counts = {row["Reason"]: row["planets"] for row in missing_counts()}
    return [
        {"LabelOrder": order, "Label": label, "candidates": counts[reason]}
        for order, (reason, label) in enumerate(MISSING_LABELS.items(), start=1)
    ]


def alt_missing_bars() -> str:
    counts = ", ".join(f"{row['candidates']} {row['Label']}" for row in missing_bars())
    return f"Of the {len(baseline_planets())} candidates: {counts}."


def zone_position_alt() -> list[dict]:
    rows = candidates()
    zero_keys = starlight_zero_keys()
    crossing = [
        row
        for row in rows
        if row["StarlightRangeKnown"]
        and (row["ZonePosHot"] < 0 or row["ZonePosCold"] > 1)
    ]
    unknown = [row for row in rows if not row["StarlightRangeKnown"]]
    zero_err = [row for row in unknown if row["PlanetKey"] in zero_keys]
    blank_err = [row for row in unknown if row["PlanetKey"] not in zero_keys]
    verb = "crosses" if len(crossing) == 1 else "cross"
    if not zero_err and not blank_err:
        tail = " and 0 have no starlight range"
    else:
        zero_text = (
            f" and {len(zero_err)} {'has' if len(zero_err) == 1 else 'have'} "
            f"{STARLIGHT_ZERO}{named(zero_err)}"
            if zero_err
            else ""
        )
        blank_text = (
            f" and {len(blank_err)} {'has' if len(blank_err) == 1 else 'have'} "
            f"{STARLIGHT_UNRECORDED}{named(blank_err)}"
            if blank_err
            else ""
        )
        tail = f"{zero_text}{blank_text}"
    return [
        {
            "alt": f"{len(crossing)} of the {len(rows)} candidates' starlight ranges "
            f"{verb} a zone edge{named(crossing)}{tail}. "
            "Chart of zone positions in shortlist order, each with its one-sigma "
            "range, against the hot edge at 0 and the cold edge at 1."
        }
    ]


def radius_range_alt() -> list[dict]:
    rows = candidates()
    crossing = [
        row
        for row in rows
        if row["RadiusRangeKnown"]
        and any(
            row["RadiusLo"] < limit < row["RadiusHi"]
            for limit in (ROCKY_MIN, ROCKY_MAX)
        )
    ]
    unknown = [row for row in rows if not row["RadiusRangeKnown"]]
    return [
        {
            "alt": range_counts(len(rows), "radius", crossing, "a rocky limit", unknown)
            + " Chart of radii in Earth radii in shortlist order, each with its "
            f"one-sigma range, against the rocky limits at {ROCKY_MIN} and {ROCKY_MAX}."
        }
    ]


def round_half_up(value: float, places: int) -> float:
    step = Decimal(1).scaleb(-places)
    return float(Decimal(repr(float(value))).quantize(step, rounding=ROUND_HALF_UP))


def sanity_solar_system() -> list[dict]:
    planets = load("RefSolarSystem")
    chosen = planets[planets["PlanetName"].isin(SANITY_PLANETS)].sort_values(
        "PlanetName"
    )
    similarity = earth_similarity(chosen["RadiusEarth"], chosen["Insolation"])
    return [
        {"PlanetName": name, "EarthSimilarity": round_half_up(value, 3)}
        for name, value in zip(chosen["PlanetName"], similarity, strict=True)
    ]


def sanity_funnel() -> list[dict]:
    """The nested funnel from all planets to the kept candidates, and how many each stage drops by reason."""
    planets = load("FactPlanet").merge(
        load("DimStar")[["StarKey", "StarTempK"]],
        on="StarKey",
        how="left",
        validate="many_to_one",
    )
    size, zone = planets["SizeClass"], planets["HZStatus"]
    rocky, in_zone = size == "Rocky", zone == "In zone"
    kept = rocky & in_zone & planets["StarTempK"].between(*STAR_TEMP)
    stages = {
        "rocky_sized": rocky,
        "in_zone_any_size": in_zone,
        "rocky_in_zone": rocky & in_zone,
        "kept": kept,
        "not_rocky_sized": ~rocky & (size != "Unknown"),
        "size_unknown": size == "Unknown",
        "too_hot": rocky & (zone == "Too hot"),
        "too_cold": rocky & (zone == "Too cold"),
        "zone_unknown": rocky & (zone == "Unknown"),
        "star_out_of_range": rocky & in_zone & ~kept,
        "dropped": ~kept,
    }
    return [
        {
            "all_planets": len(planets),
            **{name: int(mask.sum()) for name, mask in stages.items()},
        }
    ]


def data_line() -> list[dict]:
    snapshot = max(
        date.fromisoformat(value) for value in load("FactPlanet")["SnapshotDate"]
    )
    extract = f"{snapshot.day} {MONTHS[snapshot.month - 1]} {snapshot.year}"
    return [{"data_line": f"Data: NASA Exoplanet Archive, extract of {extract}."}]


def page_navigator() -> list[dict]:
    return [{"measure": "Alt Page Navigator", "alt_text": NAVIGATOR_ALT}]


def recount_functions() -> dict:
    """This module's functions and those of each page's checks/recount_<page>.py."""
    functions = dict(globals())
    for name in PAGE_RECOUNTS:
        functions |= vars(importlib.import_module(name))
    return functions


def recount() -> dict:
    check_sanity()
    functions = recount_functions()
    results = {
        entry["id"]: functions[entry["recount"]]() for entry in registry_entries()
    }
    return json.loads(json.dumps({"csv_hash": csv_hash(), "results": results}))


def main() -> None:
    RECOUNT_RESULTS.write_text(json.dumps(recount(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
