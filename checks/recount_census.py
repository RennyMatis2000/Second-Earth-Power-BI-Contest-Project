"""The Census's recounts from the organisers' CSVs, one function per query in checks/numbers/census.json."""

import math
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd
from recount import candidates, load
from recount_three_tests import first_fail_order

FAR_LIGHT_YEARS = 500
HEADER_ALT = "Alt Census Header"


def placed_planets() -> pd.DataFrame:
    """Every planet with a zone position, which is what places it on the ring, with its star's distance."""
    stars = load("DimStar")[["StarKey", "DistanceLy"]]
    frame = load("FactPlanet").merge(
        stars, on="StarKey", how="left", validate="many_to_one"
    )
    return frame[frame["HZPosition"].notna()]


def census_titles() -> dict[str, str]:
    placed = placed_planets()
    too_hot = int((placed["HZPosition"] < 0).sum())
    with_distance = placed[placed["DistanceLy"].notna()]
    far = int((with_distance["DistanceLy"] >= FAR_LIGHT_YEARS).sum())
    return {
        "Distance": (
            f"{far:,} of {len(with_distance):,} placed planets lie more than "
            f"{FAR_LIGHT_YEARS} light years away"
        ),
        "Star type": (
            f"{too_hot:,} of {len(placed):,} placed planets orbit too close to their "
            "star for liquid water"
        ),
    }


def census_deck() -> str:
    planets = load("FactPlanet")
    found = len(planets)
    rocky_in_zone = int(planets["IsBaselineCandidate"].sum())
    share = decimals(rocky_in_zone / found * 100, 2)
    return (
        "Green band: habitable zone. White rings: Venus, Earth, Mars orbits. "
        f"White discs: {rocky_in_zone:,} rocky in-zone "
        f"({share}% of {found:,})."
    )


def census_header() -> list[dict]:
    deck = census_deck()
    return [
        {"Arrangement": arrangement, "title": title, "deck": deck}
        for arrangement, title in sorted(census_titles().items())
    ]


def census_header_alt() -> list[dict]:
    return [
        {
            "Arrangement": row["Arrangement"],
            "measure": HEADER_ALT,
            "alt_text": f"{row['title']}. {row['deck']}",
        }
        for row in census_header()
    ]


STAR_BANDS = (
    (3900, "Red dwarfs"),
    (5300, "Orange dwarfs"),
    (6000, "Sun-like stars"),
    (math.inf, "Hotter stars"),
)
STAR_RANGE = (2300, 7500)
NEAR_LIGHT_YEARS = 50
METHOD_GROUPS = {"Transit": (1, "Transit"), "Radial Velocity": (2, "Radial velocity")}
OTHER_WAYS = (3, "Other ways")
ROCKY = (0.5, 1.6)
REFERENCE_SOLAR = ("Venus", "Earth", "Mars")
REFERENCE_PLANETS = ("Kepler-452 b", "Proxima Cen b")


def star_band(temperature: float) -> str | None:
    if pd.isna(temperature) or not STAR_RANGE[0] <= temperature <= STAR_RANGE[1]:
        return None
    return next(name for edge, name in STAR_BANDS if temperature < edge)


def distance_band(distance: float) -> str | None:
    if pd.isna(distance):
        return None
    if distance < NEAR_LIGHT_YEARS:
        return "Within 50 light years"
    if distance < FAR_LIGHT_YEARS:
        return "50 to 500 light years"
    return "Beyond 500 light years"


def zone_side(position: float) -> str:
    if pd.isna(position):
        return "Not placed"
    if position < 0:
        return "Too hot"
    return "In the zone" if position <= 1 else "Too cold"


def every_planet() -> pd.DataFrame:
    """Each planet with its method group, star band, distance band and zone side, worked out
    from the starter's columns as 0010 defines them."""
    discovery = load("DimDiscovery")[["DiscoveryKey", "DiscoveryMethod"]]
    stars = load("DimStar")[["StarKey", "StarTempK", "DistanceLy", "HZInnerFlux"]]
    frame = (
        load("FactPlanet")
        .merge(discovery, on="DiscoveryKey", how="left", validate="many_to_one")
        .merge(stars, on="StarKey", how="left", validate="many_to_one")
    )
    groups = frame["DiscoveryMethod"].map(lambda m: METHOD_GROUPS.get(m, OTHER_WAYS))
    frame["MethodGroupOrder"] = [order for order, _ in groups]
    frame["MethodGroup"] = [name for _, name in groups]
    frame["StarTypeBand"] = frame["StarTempK"].map(star_band)
    frame["DistanceBand"] = frame["DistanceLy"].map(distance_band)
    frame["ZoneSide"] = frame["HZPosition"].map(zone_side)
    frame["IsPlaced"] = frame["HZPosition"].notna()
    return frame


def rocky(frame: pd.DataFrame) -> pd.Series:
    return frame["RadiusEarth"].between(*ROCKY)


def census_found() -> list[dict]:
    frame = every_planet()
    return [
        {
            "MethodGroupOrder": int(order),
            "MethodGroup": name,
            "planets": len(group),
            "first_year": int(group["DiscoveryYear"].min()),
            "last_year": int(group["DiscoveryYear"].max()),
        }
        for (order, name), group in frame.groupby(["MethodGroupOrder", "MethodGroup"])
    ]


def census_placing() -> list[dict]:
    """Planets placed and not. A planet with a recorded starlight of 0 round a star with zone
    edges is the zero-starlight case; the rest of the unplaced lack starlight or a star
    temperature inside the zone model's range."""
    frame = every_planet()
    placed = frame[frame["IsPlaced"]]
    not_placed = frame[~frame["IsPlaced"]]
    zero = int(
        ((not_placed["Insolation"] == 0) & not_placed["HZInnerFlux"].notna()).sum()
    )
    return [
        {
            "planets": len(frame),
            "first_year": int(frame["DiscoveryYear"].min()),
            "last_year": int(frame["DiscoveryYear"].max()),
            "placed": len(placed),
            "not_placed": len(not_placed),
            "zero_starlight": zero,
            "no_starlight_or_temperature": len(not_placed) - zero,
            "placed_no_distance": int(placed["DistanceBand"].isna().sum()),
            "placed_with_distance": int(placed["DistanceBand"].notna().sum()),
        }
    ]


def zone_side_counts(group: pd.DataFrame) -> dict:
    placed = group[group["IsPlaced"]]
    in_zone = placed[placed["ZoneSide"] == "In the zone"]
    return {
        "placed": len(placed),
        "too_hot": int((placed["ZoneSide"] == "Too hot").sum()),
        "in_zone": len(in_zone),
        "too_cold": int((placed["ZoneSide"] == "Too cold").sum()),
        "rocky_in_zone": int(rocky(in_zone).sum()),
        "in_zone_too_big": int((in_zone["RadiusEarth"] > ROCKY[1]).sum()),
        "in_zone_no_size": int(in_zone["RadiusEarth"].isna().sum()),
        "transit": int((placed["MethodGroup"] == "Transit").sum()),
        "radial_velocity": int((placed["MethodGroup"] == "Radial velocity").sum()),
    }


def census_zone_side_all() -> list[dict]:
    return [zone_side_counts(every_planet())]


def census_zone_side_by_method() -> list[dict]:
    frame = every_planet()
    placed = frame[frame["IsPlaced"]]
    return [
        {"MethodGroupOrder": int(order), "MethodGroup": name, **zone_side_counts(group)}
        for (order, name), group in placed.groupby(["MethodGroupOrder", "MethodGroup"])
    ]


def by_band(column: str) -> list[dict]:
    """Zone side by a band column, ordered as DAX orders text, a blank band first."""
    placed = every_planet().query("IsPlaced")
    blank = placed[column].isna()
    groups = [(None, placed[blank])] + [
        (band, group) for band, group in sorted(placed[~blank].groupby(column))
    ]
    return [
        {column: band, **zone_side_counts(group)}
        for band, group in groups
        if len(group)
    ]


def census_zone_side_by_star() -> list[dict]:
    return by_band("StarTypeBand")


def census_zone_side_by_distance() -> list[dict]:
    return by_band("DistanceBand")


def blank_as_zero(value: float) -> float:
    """A blank error read as 0, as DAX's arithmetic reads BLANK, so a radius with no recorded
    error spans only itself."""
    return 0.0 if pd.isna(value) else value


def reference_values() -> list[dict]:
    solar = load("RefSolarSystem")
    rows = [
        {
            "name": row["PlanetName"],
            "zone_position": row["HZPosition"],
            "method": None,
            "year": None,
            "radius": row["RadiusEarth"],
            "radius_lo": None,
            "radius_hi": None,
            "star_temperature": None,
            "distance": None,
            "zone_side": None,
        }
        for _, row in solar[solar["PlanetName"].isin(REFERENCE_SOLAR)].iterrows()
    ]
    frame = every_planet()
    rows += [
        {
            "name": row["PlanetName"],
            "zone_position": row["HZPosition"],
            "method": row["DiscoveryMethod"],
            "year": int(row["DiscoveryYear"]),
            "radius": row["RadiusEarth"],
            "radius_lo": row["RadiusEarth"]
            - abs(blank_as_zero(row["RadiusEarthLower"])),
            "radius_hi": row["RadiusEarth"] + blank_as_zero(row["RadiusEarthUpper"]),
            "star_temperature": row["StarTempK"],
            "distance": row["DistanceLy"],
            "zone_side": row["ZoneSide"],
        }
        for _, row in frame[frame["PlanetName"].isin(REFERENCE_PLANETS)].iterrows()
    ]
    return sorted(rows, key=lambda row: row["name"])


ARRANGEMENTS = ("Distance", "Star type")
BAND_OF = {"Star type": "StarTypeBand", "Distance": "DistanceBand"}
DISTANCE_SLICES = (
    "Within 50 light years",
    "50 to 500 light years",
    "Beyond 500 light years",
)
METHOD_PHRASES = {
    "Transit": "by transit",
    "Radial velocity": "by radial velocity",
    "Other ways": "another way",
}
SINGULAR = {
    "Red dwarfs": "red dwarf",
    "Orange dwarfs": "orange dwarf",
    "Sun-like stars": "Sun-like star",
    "Hotter stars": "hotter star",
}
PLACES = {
    "Too hot": "too hot",
    "In the zone": "inside its star's habitable zone",
    "Too cold": "too cold",
}
CORNERS = {
    "Star type": {
        "top_left": "Hotter stars",
        "top_right": "Red dwarfs",
        "bottom_right": "Orange dwarfs",
        "bottom_left": "Sun-like stars",
    },
    "Distance": {
        "top_left": "Beyond 500 light years",
        "top_right": "Within 50 light years",
        "bottom_right": "50 to 500 light years",
        "bottom_left": None,
    },
}
SPACE = " "
POINTS_PER_RAY = 60
LEADERS = {"Star type": len(REFERENCE_SOLAR), "Distance": 1}
POINTS_PER_LEADER = {"Star type": 2 * POINTS_PER_RAY, "Distance": POINTS_PER_RAY}
AXIS_SPAN = 1.65
SLICE_AXIS_SPAN = 1.9
SEAT_PAGE = "The Shortlist"
SEAT_LABEL = "See its rank →"
PANEL_METHODS = ("Transit", "Radial velocity", "Other ways")
PANEL_SLICE_AND_METHOD = ("Sun-like stars", "Radial velocity")
PANEL_ARRANGEMENT = "Distance"
PANEL_PLANETS = ("Proxima Cen b", "Kepler-1649 c", "51 Peg b")
PLANET_LABELS = ("Found", "Star", "Distance", "Place")
GROUP_LABELS = ("Too hot", "In the zone", "Too cold")
NEAREST_MISS = "Nearest miss"


def rounded(value: float, places: int = 0) -> Decimal:
    """A number rounded as DAX's FORMAT rounds it: half away from zero."""
    step = Decimal(1).scaleb(-places)
    return Decimal(repr(float(value))).quantize(step, rounding=ROUND_HALF_UP)


def whole(value: float) -> str:
    return f"{rounded(value):,}"


def decimals(value: float, places: int) -> str:
    return f"{rounded(value, places):.{places}f}"


def star_slices() -> list[tuple[str, str]]:
    edges = [STAR_RANGE[0], *(edge for edge, _ in STAR_BANDS[:-1]), STAR_RANGE[1]]
    return [
        (name, f"{low:,} to {high:,} K")
        for (_, name), low, high in zip(STAR_BANDS, edges[:-1], edges[1:], strict=True)
    ]


def slice_names(arrangement: str) -> list[str]:
    if arrangement == "Distance":
        return list(DISTANCE_SLICES)
    return [name for name, _ in star_slices()]


def in_slice(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    column = "DistanceBand" if name in DISTANCE_SLICES else "StarTypeBand"
    return frame[frame[column] == name]


def drawn(frame: pd.DataFrame, arrangement: str) -> pd.DataFrame:
    return frame[frame["IsPlaced"] & frame[BAND_OF[arrangement]].notna()]


def side(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    return frame[frame["ZoneSide"] == name]


def baseline(frame: pd.DataFrame) -> pd.Series:
    return frame["IsBaselineCandidate"].astype(bool)


def census_arrange_by() -> list[dict]:
    return [
        {"Arrangement": arrangement, "slices": len(slice_names(arrangement))}
        for arrangement in ARRANGEMENTS
    ]


def layer_counts(frame: pd.DataFrame, detail: str = "PlanetName") -> dict:
    """A layer's points (its distinct Details values drawn), the rows it plots and their distinct
    Details values: one number three ways, since each row is one point."""
    return {
        "points": int(frame[detail].nunique()),
        "plotted_rows": len(frame),
        "distinct_details": int(frame[detail].nunique()),
    }


def census_orbits() -> list[dict]:
    frame = every_planet()
    rows = []
    for arrangement in ARRANGEMENTS:
        shown = drawn(frame, arrangement)
        rows.append(
            {
                "Arrangement": arrangement,
                **layer_counts(shown),
                "too_hot": len(side(shown, "Too hot")),
                "in_zone": len(side(shown, "In the zone")),
                "too_cold": len(side(shown, "Too cold")),
            }
        )
    return rows


def census_in_zone() -> list[dict]:
    frame = every_planet()
    rows = []
    for arrangement in ARRANGEMENTS:
        inked = side(drawn(frame, arrangement), "In the zone")
        inked = inked[~baseline(inked)]
        rows.append(
            {
                "Arrangement": arrangement,
                **layer_counts(inked),
                "too_big": int((inked["RadiusEarth"] > ROCKY[1]).sum()),
                "no_size": int(inked["RadiusEarth"].isna().sum()),
            }
        )
    return rows


def census_rocky() -> list[dict]:
    frame = every_planet()
    rows = []
    for arrangement in ARRANGEMENTS:
        shown = drawn(frame, arrangement)
        rows.append(
            {"Arrangement": arrangement, **layer_counts(shown[baseline(shown)])}
        )
    return rows


def census_hit() -> list[dict]:
    """The hit layer on top of the stack: every placed planet the arrangement draws, as the plotted
    layer holds them, so a hover or click on any of them lands on it."""
    frame = every_planet()
    return [
        {"Arrangement": arrangement, **layer_counts(drawn(frame, arrangement))}
        for arrangement in ARRANGEMENTS
    ]


def census_ring() -> list[dict]:
    frame = every_planet()
    return [
        {"selection": "all", **layer_counts(frame.iloc[0:0])},
        {
            "selection": REFERENCE_PLANETS[1],
            **layer_counts(frame[frame["PlanetName"] == REFERENCE_PLANETS[1]]),
        },
    ]


def census_sun() -> list[dict]:
    solar = load("RefSolarSystem")
    shown = solar[solar["PlanetName"].isin(REFERENCE_SOLAR)]
    return [
        {"Arrangement": arrangement, **layer_counts(shown)}
        for arrangement in ARRANGEMENTS
    ]


def census_dividers() -> list[dict]:
    rows = []
    for arrangement in ARRANGEMENTS:
        leader_points = POINTS_PER_LEADER[arrangement] * LEADERS[arrangement]
        points = POINTS_PER_RAY * len(slice_names(arrangement)) + leader_points
        keys = pd.DataFrame({"PlanetKey": range(1, points + 1)})
        rows.append(
            {
                "Arrangement": arrangement,
                **layer_counts(keys, "PlanetKey"),
                "leader_points": leader_points,
            }
        )
    return rows


def found_since(frame: pd.DataFrame) -> str:
    return f"found since {int(frame['DiscoveryYear'].min())}"


def census_hero() -> list[dict]:
    frame = every_planet()
    return [
        {
            "found": len(frame),
            "since": found_since(frame),
            "first_year": int(frame["DiscoveryYear"].min()),
        }
    ]


def census_hero_route() -> list[dict]:
    frame = every_planet()
    return [
        {
            "measure": "Alt Hero Route",
            "alt_text": f"Opens The method, where {len(frame):,} planets narrow to the "
            f"{int(baseline(frame).sum()):,} rocky-sized ones in the zone",
        }
    ]


def methods(frame: pd.DataFrame) -> list[tuple[int, str, pd.DataFrame]]:
    return [
        (int(order), name, group)
        for (order, name), group in frame.groupby(["MethodGroupOrder", "MethodGroup"])
    ]


def census_methods() -> list[dict]:
    frame = every_planet()
    found = methods(frame)
    axis_end = AXIS_SPAN * max(len(group) for _, _, group in found)
    return [
        {
            "MethodGroup": name,
            "order": order,
            "planets": len(group),
            "axis_end": axis_end,
        }
        for order, name, group in found
    ]


def zone_row(frame: pd.DataFrame, name: str, order: int) -> dict:
    group = in_slice(frame, name)
    return {
        "SliceName": name,
        "order": order,
        "in_zone": len(side(group, "In the zone")),
        "placed": int(group["IsPlaced"].sum()),
    }


def bar_rows(arrangement: str) -> list[dict]:
    frame = every_planet()
    rows = [
        zone_row(frame, name, order)
        for order, name in enumerate(slice_names(arrangement), 1)
    ]
    rates = [
        row["in_zone"] / row["placed"] if row["placed"] else 0.0 for row in rows
    ]
    axis_end = SLICE_AXIS_SPAN * max(rates)
    return [
        row
        | {
            "rate": rate,
            "label": f"{row['in_zone']:,} of {row['placed']:,}",
            "axis_end": axis_end,
        }
        for row, rate in zip(rows, rates, strict=True)
    ]


def census_zones() -> list[dict]:
    return bar_rows("Star type")


def census_zones_distance() -> list[dict]:
    return bar_rows("Distance")


def census_zones_by_method() -> list[dict]:
    frame = every_planet()
    rows = []
    for name in sorted(frame["MethodGroup"].unique()):
        found = frame[frame["MethodGroup"] == name]
        for arrangement in ARRANGEMENTS:
            for order, slice_name in enumerate(slice_names(arrangement), 1):
                row = zone_row(found, slice_name, order)
                rows.append(
                    {
                        "MethodGroup": name,
                        "Arrangement": arrangement,
                        "order": order,
                        "SliceName": slice_name,
                        "in_zone": row["in_zone"],
                        "placed": row["placed"],
                    }
                )
    return rows


def census_zones_filtered_axis() -> list[dict]:
    """Slice in-zone rates and dynamic axis ends under method and year cross-filters."""
    frame = every_planet()
    unfiltered_rows = [
        zone_row(frame, slice_name, order)
        for order, slice_name in enumerate(slice_names("Star type"), 1)
    ]
    unfiltered_max = max(
        row["in_zone"] / row["placed"] if row["placed"] else 0.0
        for row in unfiltered_rows
    )
    filters = [
        *((name, frame[frame["MethodGroup"] == name]) for name in sorted(frame["MethodGroup"].unique())),
        ("Year 1998", frame[frame["DiscoveryYear"] == 1998]),
        ("Year 1992", frame[frame["DiscoveryYear"] == 1992]),
    ]
    rows = []
    for label, subset in sorted(filters, key=lambda item: item[0].casefold()):
        slice_rows = [
            zone_row(subset, slice_name, order)
            for order, slice_name in enumerate(slice_names("Star type"), 1)
        ]
        rates = [
            row["in_zone"] / row["placed"] if row["placed"] else 0.0
            for row in slice_rows
        ]
        filtered_max = max(rates)
        axis_end = SLICE_AXIS_SPAN * (filtered_max if filtered_max > 0 else unfiltered_max)
        for row, rate in zip(slice_rows, rates, strict=True):
            rows.append(
                {
                    "filter": label,
                    "order": row["order"],
                    "SliceName": row["SliceName"],
                    "in_zone": row["in_zone"],
                    "placed": row["placed"],
                    "rate": rate,
                    "axis_end": axis_end,
                }
            )
    return rows


def not_placed_note(frame: pd.DataFrame, arrangement: str) -> str:
    not_placed = int((~frame["IsPlaced"]).sum())
    if arrangement == "Distance":
        no_distance = int((frame["IsPlaced"] & frame["DistanceBand"].isna()).sum())
        return (
            f"{not_placed + no_distance:,} not drawn: {not_placed:,} can't be placed, "
            f"{no_distance:,} no distance"
        )
    return f"{not_placed:,} can't be placed: no starlight or zone edges recorded"


def census_note() -> list[dict]:
    frame = every_planet()
    return [
        {"Arrangement": arrangement, "note": not_placed_note(frame, arrangement)}
        for arrangement in ARRANGEMENTS
    ]


def census_labels() -> list[dict]:
    frame = every_planet()
    ranges = dict(star_slices())
    rows = []
    for arrangement in ARRANGEMENTS:
        row = {"Arrangement": arrangement}
        for corner, name in CORNERS[arrangement].items():
            if name is None:
                row[corner], row[f"{corner}_detail"] = SPACE, SPACE
                continue
            row[corner] = name
            if arrangement == "Star type":
                row[f"{corner}_detail"] = ranges[name]
                continue
            placed = int(in_slice(frame, name)["IsPlaced"].sum())
            nearest = "the nearest " if name == DISTANCE_SLICES[0] else ""
            row[f"{corner}_detail"] = f"{nearest}{placed:,} placed"
        star_type = arrangement == "Star type"
        row["sun_heading"] = "the Sun's planets" if star_type else SPACE
        for name in REFERENCE_SOLAR:
            row[f"sun_{name.lower()}"] = name if star_type else SPACE
        row["sun_distance"] = (
            SPACE
            if star_type
            else f"{', '.join(REFERENCE_SOLAR[:-1])} and {REFERENCE_SOLAR[-1]}, "
            "0 light years"
        )
        rows.append(row)
    return rows


def top_method(frame: pd.DataFrame) -> str:
    counts = frame.groupby("MethodGroup").size()
    return counts.idxmax()


def nearest_miss(group: pd.DataFrame) -> tuple[str, str] | None:
    """The in-zone planet with the smallest size. A size with no recorded error has no range:
    it shows alone, marked estimated when it was estimated from mass, and the limit it misses is
    read from the size itself."""
    sized = side(group, "In the zone").dropna(subset=["RadiusEarth"])
    if sized.empty:
        return None
    ties = sized[sized["RadiusEarth"] == sized["RadiusEarth"].min()]
    radius = ties["RadiusEarth"].min()
    low = (ties["RadiusEarth"] - ties["RadiusEarthLower"].abs()).min()
    high = (ties["RadiusEarth"] + ties["RadiusEarthUpper"]).min()
    ranged = not (pd.isna(low) or pd.isna(high))
    if not ranged:
        low = high = radius
    distance = ties["DistanceLy"].min()
    if radius > ROCKY[1]:
        where = f"{'across' if low < ROCKY[1] else 'above'} the {ROCKY[1]} limit"
    else:
        where = f"{'across' if high > ROCKY[0] else 'below'} the {ROCKY[0]} limit"
    away = "" if pd.isna(distance) else f"; {whole(distance)} light years away"
    if ranged:
        size = f" ({decimals(low, 2)} to {decimals(high, 2)})"
    else:
        size = ", estimated" if ties["RadiusSource"].max() == "Estimated" else ""
    named = (
        f"Nearest miss {ties['PlanetName'].min()}, {decimals(radius, 2)} × Earth{size}"
    )
    return named, where + away


def zone_reason(group: pd.DataFrame) -> str:
    in_zone = side(group, "In the zone")
    sizes = in_zone["RadiusEarth"]
    if in_zone.empty or rocky(in_zone).sum():
        return ""
    parts = [
        (count, words)
        for count, words in (
            (int((sizes > ROCKY[1]).sum()), "too big"),
            (int((sizes < ROCKY[0]).sum()), "too small"),
            (int(sizes.isna().sum()), "no radius"),
        )
        if count
    ]
    if len(parts) == 1:
        [(_, words)] = parts
        return f", {'' if len(in_zone) == 1 else 'all '}{words}"
    return ": " + ", ".join(f"{count:,} {words}" for count, words in parts)


def panel_rows(state: str, group: pd.DataFrame, frame: pd.DataFrame) -> dict:
    hot, cold = len(side(group, "Too hot")), len(side(group, "Too cold"))
    in_zone = len(side(group, "In the zone"))
    rows = {f"row_{n}": SPACE for n in range(1, 6)}
    if state == "planet":
        [planet] = group.to_dict("records")
        distance = planet["DistanceLy"]
        if pd.isna(distance):
            where = "Distance not recorded"
        else:
            shown = decimals(distance, 1) if distance < 10 else whole(distance)
            where = f"Distance {shown} light years" + (
                ", the nearest" if distance == frame["DistanceLy"].min() else ""
            )
        rows |= {
            "row_1": f"Found {METHOD_PHRASES[planet['MethodGroup']]}, "
            f"{int(planet['DiscoveryYear'])}",
            "row_2": f"Star {SINGULAR[planet['StarTypeBand']]}, "
            f"{whole(planet['StarTempK'])} K",
            "row_3": where,
            "row_4": f"Place {PLACES[planet['ZoneSide']]}",
        }
        return rows
    rows["row_1"] = f"Too hot {hot:,}"
    rows["row_2"] = f"In the zone {in_zone:,}"
    rows["row_3"] = f"Too cold {cold:,}"
    if state == "all":
        pass
    elif state == "method":
        every = side(frame, "In the zone")
        most = every.groupby("MethodGroup").size().max()
        rows["row_2"] += f" of {len(every):,}" + (
            ", the most" if in_zone == most else ""
        )
    else:
        rows["row_2"] += zone_reason(group)
        miss = (
            nearest_miss(group) if not rocky(side(group, "In the zone")).sum() else None
        )
        if miss:
            rows["row_4"], rows["row_5"] = miss
    return rows


def panel_labels(rows: dict, planet: bool) -> list[str]:
    if planet:
        return list(PLANET_LABELS)
    miss = NEAREST_MISS if rows["row_4"].startswith(NEAREST_MISS) else SPACE
    return [*GROUP_LABELS, miss]


def panel_entry(
    order: int, selection: str, heading: str, rows: dict, planet: bool = False
) -> dict:
    shown = [text for text in rows.values() if text.strip()]
    split = {}
    for number, label in enumerate(panel_labels(rows, planet), 1):
        text = rows[f"row_{number}"]
        split[f"label_{number}"] = label
        split[f"value_{number}"] = text if not label.strip() else text[len(label) + 1 :]
    return {
        "order": order,
        "selection": selection,
        "heading": heading,
        **rows,
        **split,
        "measure": "Alt Panel",
        "alt_text": f"{heading}: {'; '.join(shown)}",
    }


def census_panel() -> list[dict]:
    return [
        {
            key: value
            for key, value in entry.items()
            if key not in ("measure", "alt_text")
        }
        for entry in panel_entries()
    ]


def census_panel_alt() -> list[dict]:
    return [
        {key: entry[key] for key in ("order", "selection", "measure", "alt_text")}
        for entry in panel_entries()
    ]


TWO_METHOD_SELECTIONS = (
    ("Radial velocity", "Other ways"),
    ("Transit", "Radial velocity"),
)


def census_panel_two_methods() -> list[dict]:
    """The panel and its alt text under two-method multi-selections on How they were found."""
    frame = every_planet()
    rows = []
    for order, pair in enumerate(TWO_METHOD_SELECTIONS, 1):
        group = frame[frame["MethodGroup"].isin(pair)]
        placed = int(group["IsPlaced"].sum())
        entry = panel_entry(
            order,
            " and ".join(pair),
            f"All {placed:,} placed",
            panel_rows("all", group, frame),
        )
        rows.append(
            {
                key: entry[key]
                for key in (
                    "order",
                    "selection",
                    "heading",
                    "row_1",
                    "row_2",
                    "row_3",
                    "row_4",
                    "row_5",
                    "measure",
                    "alt_text",
                )
            }
        )
    return rows


def slice_and_method(order: int, frame: pd.DataFrame, name: str, method: str) -> dict:
    group = in_slice(frame, name)
    group = group[group["MethodGroup"] == method]
    selection = f"{name} {METHOD_PHRASES[method]}"
    heading = f"{name.replace(' light years', ' ly')}, {method.lower()}"
    return panel_entry(
        order, selection, heading, panel_rows("slice and method", group, frame)
    )


def arrangement_entries(order: int, frame: pd.DataFrame) -> list[dict]:
    """The panel with no slice or planet selected in the other arrangement: it counts the planets
    that arrangement draws, all of them and each method's."""
    shown = drawn(frame, PANEL_ARRANGEMENT)
    entries = [
        panel_entry(
            order,
            f"{PANEL_ARRANGEMENT}: all",
            f"All {len(shown):,} placed",
            panel_rows("all", shown, shown),
        )
    ]
    for number, method in enumerate(PANEL_METHODS, order + 1):
        group = shown[shown["MethodGroup"] == method]
        entries.append(
            panel_entry(
                number,
                f"{PANEL_ARRANGEMENT}: {method}",
                f"Found {METHOD_PHRASES[method]}",
                panel_rows("method", group, shown),
            )
        )
    return entries


def panel_entries() -> list[dict]:
    frame = every_planet()
    placed = int(frame["IsPlaced"].sum())
    entries = [
        panel_entry(1, "all", f"All {placed:,} placed", panel_rows("all", frame, frame))
    ]
    for order, method in enumerate(PANEL_METHODS, 2):
        group = frame[frame["MethodGroup"] == method]
        heading = f"Found {METHOD_PHRASES[method]}"
        entries.append(
            panel_entry(order, method, heading, panel_rows("method", group, frame))
        )
    names = slice_names("Star type") + slice_names("Distance")
    for order, name in enumerate(names, 2 + len(PANEL_METHODS)):
        group = in_slice(frame, name)
        heading = f"{name}, {int(group['IsPlaced'].sum()):,} placed"
        entries.append(
            panel_entry(order, name, heading, panel_rows("slice", group, frame))
        )
    entries.append(slice_and_method(len(entries) + 1, frame, *PANEL_SLICE_AND_METHOD))
    for order, planet in enumerate(PANEL_PLANETS, len(entries) + 1):
        group = frame[frame["PlanetName"] == planet]
        entries.append(
            panel_entry(
                order, planet, planet, panel_rows("planet", group, frame), planet=True
            )
        )
    for name in names:
        for method in PANEL_METHODS:
            if (name, method) != PANEL_SLICE_AND_METHOD:
                entries.append(slice_and_method(len(entries) + 1, frame, name, method))
    return entries + arrangement_entries(len(entries) + 1, frame)


def seat_entry(order: int, selection: str, planet: dict | None, total: int) -> dict:
    opens = planet is not None and bool(planet["IsBaselineCandidate"])
    if opens:
        alt = (
            f"See its rank: opens {selection} on {SEAT_PAGE}, one of the "
            f"{total:,} rocky-sized planets in the zone"
        )
    else:
        alt = (
            f"See its rank: does nothing until one of the {total:,} rocky-sized "
            "planets in the zone is selected"
        )
    return {
        "order": order,
        "selection": selection,
        "label": SEAT_LABEL if opens else SPACE,
        "route": SEAT_PAGE if opens else None,
        "measure": "Alt Seat Route",
        "alt_text": alt,
    }


def census_seat() -> list[dict]:
    frame = every_planet()
    total = int(baseline(frame).sum())
    planets = frame.set_index("PlanetName")
    first_planet = 2 + len(PANEL_METHODS) + 7 + 1
    return [seat_entry(1, "all", None, total)] + [
        seat_entry(order, name, planets.loc[name].to_dict(), total)
        for order, name in enumerate(PANEL_PLANETS, first_planet)
    ]


def alt_texts(frame: pd.DataFrame, arrangement: str) -> dict[str, str]:
    shown = drawn(frame, arrangement)
    by = arrangement.lower()
    inked = side(frame, "In the zone")
    inked = inked[~baseline(inked)]
    sizes = inked["RadiusEarth"]
    rocky_by_slice = [
        f"{name} {int(baseline(in_slice(frame, name)).sum())}"
        for name in slice_names(arrangement)
        if baseline(in_slice(frame, name)).sum()
    ]
    solar = load("RefSolarSystem").set_index("PlanetName")
    positions = ", ".join(
        f"{name} {decimals(solar.loc[name, 'HZPosition'], 2)}"
        for name in REFERENCE_SOLAR
    )
    ray = (
        ", on the 12 o'clock ray at 0 light years"
        if arrangement == "Distance"
        else f", on the Sun's ray at {whole(solar.loc[list(REFERENCE_SOLAR), 'StarTempK'].max())} K"
    )
    bands = {name: span.replace(" to ", "–") for name, span in star_slices()}
    zones = "; ".join(
        f"{name}{f' ({bands[name]})' if name in bands else ''} "
        f"{len(side(in_slice(frame, name), 'In the zone')):,} of "
        f"{int(in_slice(frame, name)['IsPlaced'].sum()):,}"
        for name in slice_names(arrangement)
    )
    found = ", ".join(f"{name} {len(group):,}" for _, name, group in methods(frame))
    ink_parts = ", ".join(
        f"{count:,} {words}"
        for count, words in (
            (int((sizes > ROCKY[1]).sum()), "too big"),
            (int((sizes < ROCKY[0]).sum()), "too small"),
            (int(sizes.isna().sum()), "with no radius recorded"),
        )
        if count
    )
    return {
        "Alt Arrange By": "Arrange the planets by star type or by distance; now by "
        f"{by}, in {len(slice_names(arrangement))} slices",
        "Alt Hero": f"{len(frame):,} {found_since(frame)}",
        "Alt In Zone": f"{len(inked):,} planets inside their star's habitable zone but not "
        f"rocky-sized, drawn as dark circles with light borders: {ink_parts}",
        "Alt Methods": f"How they were found: {found}",
        "Alt Orbits": f"{len(shown):,} placed planets drawn round their stars by {by}: "
        f"{len(side(shown, 'Too hot')):,} too hot, "
        f"{len(side(shown, 'In the zone')):,} in the zone, "
        f"{len(side(shown, 'Too cold')):,} too cold",
        "Alt Rocky In Zone": f"{int(baseline(frame).sum()):,} rocky-sized planets inside "
        f"their star's habitable zone, drawn as white discs; by {by}: "
        + ", ".join(rocky_by_slice),
        "Alt Sun Planets": f"The Sun's planets for reference, at zone positions {positions}"
        + ray,
        "Alt Zones": f"Zone share by {by}: {zones}. "
        + not_placed_note(frame, arrangement),
    }


def census_alt() -> list[dict]:
    frame = every_planet()
    texts = {arrangement: alt_texts(frame, arrangement) for arrangement in ARRANGEMENTS}
    return [
        {
            "Arrangement": arrangement,
            "measure": measure,
            "alt_text": texts[arrangement][measure],
        }
        for measure in sorted(texts[ARRANGEMENTS[0]])
        for arrangement in ARRANGEMENTS
    ]


def planet_card_outside_21() -> list[dict]:
    """The Planet card over every planet outside the 21, as a hover on The Census's hit layer
    filters one planet name: the card names that planet, is the short card (each planet has a
    first failing test, in the order The method tests them) and never shows seat 1."""
    frame = load("FactPlanet")
    outside = frame[~frame["IsBaselineCandidate"].astype(bool)]
    seat_one = next(row for row in candidates() if row["ShortlistRank"] == 1)
    fails = outside.apply(first_fail_order, axis=1)
    return [
        {
            "outside": int(outside["PlanetName"].nunique()),
            "own_name": len(outside),
            "short": int(fails.between(1, 7).sum()),
            "seat_1": int((outside["PlanetKey"] == seat_one["PlanetKey"]).sum()),
        }
    ]


SHOWING_ALT = "Alt Census Showing"


def showing_row(
    slice_key: int, slice_name: str | None, method: tuple, frame: pd.DataFrame
) -> dict:
    method_order, method_name = method
    picked = " · ".join(name for name in (slice_name, method_name) if name)
    group = in_slice(frame, slice_name) if slice_name else frame
    if method_name:
        group = group[group["MethodGroup"] == method_name]
    placed = int(group["IsPlaced"].sum())
    return {
        "slice_key": slice_key,
        "method_order": method_order,
        "showing": f"Showing: {picked}" if picked else None,
        "measure": SHOWING_ALT,
        "alt_text": f"Showing line: {picked}, {placed:,} placed planets in view"
        if picked
        else f"Showing line: blank, nothing picked, all {len(frame):,} planets in view",
    }


def census_showing() -> list[dict]:
    """The Showing line with nothing picked, each slice, each method and each slice with each
    method: the slice and the method a click picked, joined by a middle dot, and the placed
    planets they leave in view."""
    frame = every_planet()
    slices = [
        (base + order, name)
        for base, arrangement in ((10, "Star type"), (20, "Distance"))
        for order, name in enumerate(slice_names(arrangement), start=1)
    ]
    methods = [*METHOD_GROUPS.values(), OTHER_WAYS]
    return [
        showing_row(slice_key, slice_name, method, frame)
        for slice_key, slice_name in [(0, None), *slices]
        for method in [(0, None), *methods]
    ]


def census_showing_text() -> list[dict]:
    return [
        {key: row[key] for key in ("slice_key", "method_order", "showing")}
        for row in census_showing()
    ]


def census_showing_alt() -> list[dict]:
    return [
        {key: row[key] for key in ("slice_key", "method_order", "measure", "alt_text")}
        for row in census_showing()
    ]


def census_discoveries() -> list[dict]:
    years = load("DimYear")["Year"]
    counts = every_planet().groupby("DiscoveryYear").size()
    return [
        {"Year": int(year), "planets": int(counts.get(year, 0))}
        for year in sorted(years)
    ]


def transit_bias_note(frame: pd.DataFrame) -> str:
    hot = side(frame, "Too hot")
    hot_transit = int((hot["MethodGroup"] == "Transit").sum())
    in_zone = side(frame, "In the zone")
    zone_rv = int((in_zone["MethodGroup"] == "Radial velocity").sum())
    return (
        f"Too-hot: {whole(hot_transit / len(hot) * 100)}% by transit; in-zone: "
        f"{whole(zone_rv / len(in_zone) * 100)}% by radial velocity."
    )


def census_bias_note() -> list[dict]:
    return [{"note": transit_bias_note(every_planet())}]


def census_discoveries_alt(frame: pd.DataFrame) -> str:
    years = frame.groupby("DiscoveryYear").size()
    first_year = int(load("DimYear")["Year"].min())
    last_year = int(load("DimYear")["Year"].max())
    peak_year = int(min(years.items(), key=lambda item: (-item[1], item[0]))[0])
    peak_found = int(years.loc[peak_year])
    return (
        f"Discoveries per year from {first_year} to {last_year}: "
        f"{len(frame):,} planets, peaking in {peak_year} with {peak_found:,}; "
        "lines mark 2009 (Kepler) and 2018 (TESS)."
    )


def census_new_alt() -> list[dict]:
    frame = every_planet()
    return [
        {
            "measure": "Alt Census Discoveries",
            "alt_text": census_discoveries_alt(frame),
        },
        {"measure": "Alt Transit Bias Note", "alt_text": transit_bias_note(frame)},
    ]
