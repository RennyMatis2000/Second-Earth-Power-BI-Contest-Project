"""Audit the starter data and model, and write docs/data-audit.md.

Run `uv run python checks/audit.py` to rewrite the doc; checks/test_audit.py fails while the
committed doc differs from a fresh run. Every audited number comes from the starter CSVs, the
TMDL text or the committed DAX export in checks/dax-results.json. PLANNED holds the expected
figures written in docs/decisions/ and the starter's Data Dictionary, kept so the doc can flag
where the audit disagrees with an early figure; NOTES says which value is right and why.
"""

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from statistics import NormalDist

import pandas as pd
from recount import STARTER_TABLES, audit_esi, csv_hash, earth_similarity, load
from write_results import DAX_RESULTS, MODEL_DEFINITION

ROOT = Path(__file__).resolve().parent.parent
AUDIT_DOC = ROOT / "docs" / "data-audit.md"

ARCH = "architecture.md"
CSV_PROFILE = "starter CSV profile"
ROCKY = (0.5, 1.6)
STAR_TEMP = (2300, 7500)
ESI_TOLERANCE = 0.0005
PARITY_TOLERANCE = 1e-9
FLOAT_NOISE = 1e-12
ORBIT_TOLERANCE = 0.001
TIERS = ("Observe now", "Re-measure first", "Measure size first", "Hold")
TRAPPIST = ("TRAPPIST-1 e", "TRAPPIST-1 f", "TRAPPIST-1 g")
DISPUTED = ("GJ 667 C e", "GJ 667 C f", "Kepler-186 f")
OBSERVE = (
    "Kepler-1649 c",
    "TRAPPIST-1 e",
    "Kepler-1229 b",
    "TRAPPIST-1 f",
    "TRAPPIST-1 g",
)
HIGH = ("Kepler-1649 c", "Kepler-1229 b", "Kepler-62 f")

PLANNED = {
    "rows.FactPlanet": (6470, f"{ARCH}, Starter tables"),
    "rows.DimStar": (4862, f"{ARCH}, Starter tables"),
    "rows.DimDiscovery": (139, f"{ARCH}, Starter tables"),
    "rows.DimYear": (35, f"{ARCH}, Starter tables"),
    "rows.RefSolarSystem": (8, f"{ARCH}, Starter tables"),
    "grain.planet": (True, f"{ARCH}, Starter tables"),
    "grain.discovery": (True, f"{ARCH}, Starter tables"),
    "era.early_end": ("2008", f"{ARCH}, Starter tables"),
    "era.kepler": ("2009 to 2017", f"{ARCH}, Starter tables"),
    "era.tess_start": ("2018", f"{ARCH}, Starter tables"),
    "model.relationships": (3, f"{ARCH}, Starter tables"),
    "model.dimensions": (True, f"{ARCH}, Starter tables"),
    "transit.field": ((), CSV_PROFILE),
    "transit.baseline": (12, CSV_PROFILE),
    "transit.same": (True, CSV_PROFILE),
    "rv.baseline": (9, CSV_PROFILE),
    "rv.estimated": (True, CSV_PROFILE),
    "lower.radius": (4488, CSV_PROFILE),
    "lower.starlight": (4742, CSV_PROFILE),
    "lower.positive": (0, f"{ARCH}, Starter tables"),
    "starlight.zero_error": (39, "0008-uncertainty.md"),
    "starlight.missing": (596, "0008-uncertainty.md"),
    "quirk.low_starlight": (5, f"{ARCH}, Calculated columns"),
    "quirk.no_edges": (19, f"{ARCH}, Calculated columns"),
    "quirk.lower_limit_ranged": (2, f"{ARCH}, Calculated columns"),
    "hz.In zone": (188, CSV_PROFILE),
    "hz.Too hot": (5248, CSV_PROFILE),
    "hz.Too cold": (397, CSV_PROFILE),
    "hz.Unknown": (637, CSV_PROFILE),
    "model_range.Within": (4503, CSV_PROFILE),
    "model_range.No star temperature": (297, CSV_PROFILE),
    "model_range.Outside model range": (44, CSV_PROFILE),
    "model_range.Extrapolated": (18, CSV_PROFILE),
    "baseline.count": (21, f"{ARCH}, Definitions"),
    "baseline.rule": (True, "the starter's Data Dictionary"),
    "confidence.High": (3, CSV_PROFILE),
    "confidence.Medium": (9, CSV_PROFILE),
    "confidence.Low": (9, CSV_PROFILE),
    "confidence.high_names": (HIGH, CSV_PROFILE),
    "disputed.names": (DISPUTED, "0002-definition.md"),
    "disputed.without": (18, f"{ARCH}, Definitions"),
    "extrapolated.names": (TRAPPIST, f"{ARCH}, Calculated columns"),
    "spectral.M": (17, CSV_PROFILE),
    "spectral.K": (4, CSV_PROFILE),
    "spectral.G": (0, CSV_PROFILE),
    "distance.nearest": ("Proxima Cen b, 4.2", CSV_PROFILE),
    "distance.farthest": ("Kepler-442 b, 1,193.6", CSV_PROFILE),
    "missing.radius": (9, f"{ARCH}, MissingReason"),
    "missing.starlight": (1, f"{ARCH}, MissingReason"),
    "missing.msini": (8, f"{ARCH}, MissingReason"),
    "missing.mass_estimated": (7, f"{ARCH}, MissingReason"),
    "missing.upper": (("Kepler-62 f", "LP 890-9 c"), f"{ARCH}, MissingReason"),
    "missing.extrapolated": (3, f"{ARCH}, MissingReason"),
    "whole.flags_any": (13, CSV_PROFILE),
    "whole.flags_estimated": (7, CSV_PROFILE),
    "whole.flags": (6, "0002-definition.md"),
    "whole.flags_names": (HIGH + TRAPPIST, CSV_PROFILE),
    "whole.flags_no_trappist": (3, "0002-definition.md"),
    "whole.ranges": (5, "0005-verdicts.md"),
    "whole.ranges_no_trappist": (2, "0005-verdicts.md"),
    "whole.kepler62f": (True, f"{ARCH}, Definitions"),
    "tier.Observe now": (5, f"{ARCH}, Calculated columns"),
    "tier.Re-measure first": (6, f"{ARCH}, Calculated columns"),
    "tier.Measure size first": (7, f"{ARCH}, Calculated columns"),
    "tier.Hold": (3, f"{ARCH}, Calculated columns"),
    "tier.observe_names": (OBSERVE, f"{ARCH}, Calculated columns"),
    "tier.hold_names": (DISPUTED, "0002-definition.md"),
    "rank.first": ("Kepler-1649 c", f"{ARCH}, Calculated columns"),
    "rank.trappist_next_four": (3, f"{ARCH}, story sentences"),
    "rank.split_ties": (("0.845", "0.897"), f"{ARCH}, Calculated columns"),
    "reason.Kepler-1652 b": (
        ("starlight range crosses the hot edge", "radius range crosses 1.6"),
        f"{ARCH}, Calculated columns",
    ),
    "reason.TOI-700 d": (
        ("starlight range crosses the hot edge",),
        f"{ARCH}, story sentences",
    ),
    "chance.Kepler-1649 c": ("0.918 (92%)", f"{ARCH}, Calculated columns"),
    "chance.TOI-700 d": ("0.825 (83%)", f"{ARCH}, Calculated columns"),
    "chance.Kepler-62 f": ("none", f"{ARCH}, Calculated columns"),
    "chance.kepler1649c_cold": ("8%", "0008-uncertainty.md"),
    "chance.partly": ("7, from 54% to 83%", "0008-uncertainty.md"),
    "chance.no_rocky": (9, "0008-uncertainty.md"),
    "chance.in_unit": (True, "0008-uncertainty.md"),
    "def.Action tiers": (21, f"{ARCH}, Definitions"),
    "def.Tiers without disputed": (18, f"{ARCH}, Definitions"),
    "def.Organisers' certainty flags with a measured radius": (
        6,
        f"{ARCH}, Definitions",
    ),
    "def.The same without TRAPPIST-1": (3, f"{ARCH}, Definitions"),
    "def.Earth Similarity alone": (21, f"{ARCH}, Definitions"),
    "def.first_count": ("4 of 5", f"{ARCH}, story sentences"),
    "def.esi_first": ("TOI-700 d", f"{ARCH}, story sentences"),
    "def.esi_second": (("Kepler-1649 c", "GJ 3378 b"), f"{ARCH}, Definitions"),
    "def.matrix": (
        (
            "Kepler-1649 c",
            "TRAPPIST-1 e",
            "Kepler-1229 b",
            "Kepler-62 f",
            "TOI-700 d",
            "GJ 3378 b",
        ),
        f"{ARCH}, Definitions",
    ),
    "funnel.all": (6470, f"{ARCH}, funnel"),
    "funnel.rocky": (1207, f"{ARCH}, funnel"),
    "funnel.zone": (21, f"{ARCH}, funnel"),
    "funnel.star": (21, f"{ARCH}, funnel"),
    "funnel.not_rocky": (5256, f"{ARCH}, funnel"),
    "funnel.size_unknown": (7, f"{ARCH}, funnel"),
    "funnel.too_hot": (1103, f"{ARCH}, funnel"),
    "funnel.too_cold": (3, f"{ARCH}, funnel"),
    "funnel.zone_unknown": (80, f"{ARCH}, funnel"),
    "funnel.star_out": (0, f"{ARCH}, funnel"),
    "funnel.koi55": (("KOI-55 b", "KOI-55 c"), f"{ARCH}, funnel"),
    "funnel.dropped": (6449, "0002-definition.md"),
    "funnel.total": (6470, "0002-definition.md"),
    "funnel.any_size": (188, f"{ARCH}, funnel"),
    "funnel.baseline": (True, "0002-definition.md"),
    "census.transit_share": ("74%", f"{ARCH}, story sentences"),
    "method.Transit": (4799, CSV_PROFILE),
    "method.Radial Velocity": (1205, CSV_PROFILE),
    "method.Microlensing": (294, CSV_PROFILE),
    "method.Imaging": (98, CSV_PROFILE),
    "method.others": (74, CSV_PROFILE),
    "census.plotted": (6067, f"{ARCH}, Pages"),
    "census.no_period": (353, f"{ARCH}, Measures"),
    "census.no_radius": (47, f"{ARCH}, Measures"),
    "census.neither": (3, f"{ARCH}, Measures"),
    "census.not_plotted": (403, f"{ARCH}, Measures"),
    "solar.in_fact": ((), f"{ARCH}, Starter tables"),
    "solar.related": (False, "the starter's Data Dictionary"),
    "solar.inner": ("1.107", f"{ARCH}, Starter tables"),
    "solar.outer": ("0.356", f"{ARCH}, Starter tables"),
    "solar.Earth_esi": ("1.000", f"{ARCH}, Starter tables"),
    "solar.Venus_esi": ("0.778", f"{ARCH}, Starter tables"),
    "solar.Earth_pos": ("0.09", f"{ARCH}, Terms"),
    "solar.Mars_pos": ("0.83", f"{ARCH}, Terms"),
    "solar.r_in": ("0.950", f"{ARCH}, Calculated tables"),
    "solar.r_out": ("1.676", f"{ARCH}, Calculated tables"),
    "solar.Earth_au": ("1.000", f"{ARCH}, Calculated tables"),
    "solar.Mars_au": ("1.524", f"{ARCH}, Calculated tables"),
    "solar.within": (True, f"{ARCH}, Calculated tables"),
    "esi.scored": (5835, f"{ARCH}, Verification"),
    "esi.pandas": (0, "the starter's Data Dictionary"),
    "esi.dax": (0, "the starter's Data Dictionary"),
    "esi.parity": (0, "the starter's Data Dictionary"),
}

NOTES = {
    "model.relationships": (
        "The audit is right. Desktop's auto date/time is on in the starter, so besides the "
        "three expected relationships the model relates FactPlanet[SnapshotDate] to the hidden "
        "LocalDateTable Desktop generates. It changes nothing the report shows, since every "
        "planet has the same snapshot date, and the starter-unchanged test keeps it as it is. "
        "architecture.md was updated to name all four."
    ),
    "quirk.low_starlight": (
        "The audit is right under architecture.md's own rule: StarlightLo is blank only when "
        "an error is missing or 0, so a planet with a recorded error whose lower bound lands "
        "exactly on 0 (TIC 393818343 b, whose lower error equals its starlight) counts as "
        "well. The early estimate used a strict below-zero test. None of these planets is a "
        "baseline candidate, so no column or tier changes. architecture.md was updated to "
        "give the audited count."
    ),
}


@dataclass(frozen=True)
class Fact:
    key: str
    label: str
    value: object
    query: str | None = None


@dataclass
class Section:
    title: str
    intro: str
    facts: list[Fact]
    tables: list[str] = field(default_factory=list)
    producer: str = ""


@dataclass
class Audit:
    sections: list[Section]
    esi_mismatches: dict[str, int]
    csv_hash: str


@dataclass(frozen=True)
class Starter:
    tables: dict[str, pd.DataFrame]
    joined: pd.DataFrame
    candidates: pd.DataFrame
    dax: dict


def count(mask: pd.Series) -> int:
    return int(mask.sum())


def names(frame: pd.DataFrame) -> tuple[str, ...]:
    return tuple(str(name) for name in frame["PlanetName"])


def dec(value: float, places: int) -> str:
    return f"{value:,.{places}f}"


def percent(value: float) -> str:
    return f"{math.floor(value * 100 + 0.5)}%"


def sci(value: float) -> str:
    mantissa, exponent = f"{value:.0e}".split("e")
    return f"{mantissa}e{int(exponent)}"


def show(value: object) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, tuple):
        return ", ".join(value) if value else "none"
    return str(value)


def agrees(value: object, planned: object) -> bool:
    if isinstance(value, tuple) and isinstance(planned, tuple):
        return sorted(value) == sorted(planned)
    return type(value) is type(planned) and value == planned


def table(header: list[str], rows: list[list[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(show(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def ln(values: pd.Series) -> pd.Series:
    return values.where(values > 0).map(math.log, na_action="ignore")


def below(limit: float, mode: float, low: float, high: float) -> float:
    phi = NormalDist().cdf
    if limit <= mode:
        return 2 * low / (low + high) * phi((limit - mode) / low)
    return 1 - 2 * high / (low + high) * (1 - phi((limit - mode) / high))


def chance(mode, lower, upper, known, top, bottom) -> float | None:
    if not known:
        return None
    low, high = abs(lower), abs(upper)
    return below(top, mode, low, high) - below(bottom, mode, low, high)


def with_ranges(frame: pd.DataFrame) -> pd.DataFrame:
    radius, starlight = frame["RadiusEarth"], frame["Insolation"]
    radius_lo = radius - frame["RadiusEarthLower"].abs()
    radius_hi = radius + frame["RadiusEarthUpper"]
    recorded = (
        frame["InsolationLower"].notna()
        & frame["InsolationUpper"].notna()
        & (frame["InsolationLower"] != 0)
        & (frame["InsolationUpper"] != 0)
    )
    starlight_lo = (starlight - frame["InsolationLower"].abs()).where(recorded)
    starlight_hi = (starlight + frame["InsolationUpper"]).where(recorded)
    return frame.assign(
        RadiusLo=radius_lo,
        RadiusHi=radius_hi,
        StarlightLo=starlight_lo,
        StarlightHi=starlight_hi,
        RadiusRangeKnown=radius_lo.notna()
        & radius_hi.notna()
        & (radius_lo != radius)
        & (radius_hi != radius)
        & (frame["RadiusSource"] != "Estimated"),
        StarlightRangeKnown=starlight_lo.notna()
        & starlight_hi.notna()
        & (starlight_lo != starlight)
        & (starlight_hi != starlight),
    )


def with_zone_positions(frame: pd.DataFrame) -> pd.DataFrame:
    inner, outer = frame["HZInnerFlux"], frame["HZOuterFlux"]
    span = ln(outer / inner)
    known = frame["StarlightRangeKnown"]
    return frame.assign(
        ZonePosHot=ln(frame["StarlightHi"] / inner).where(known) / span,
        ZonePosCold=ln(frame["StarlightLo"] / inner).where(known) / span,
    )


def has_zero_starlight_error(row: pd.Series) -> bool:
    return bool(
        pd.notna(row["InsolationLower"])
        and pd.notna(row["InsolationUpper"])
        and (row["InsolationLower"] == 0 or row["InsolationUpper"] == 0)
    )


def remeasure_reasons(row: pd.Series) -> tuple[str, ...]:
    reasons = []
    if not row["StarlightRangeKnown"]:
        reasons.append(
            "starlight error given as 0"
            if has_zero_starlight_error(row)
            else "starlight error not recorded"
        )
    else:
        if row["ZonePosHot"] < 0:
            reasons.append("starlight range crosses the hot edge")
        if row["ZonePosCold"] > 1:
            reasons.append("starlight range crosses the cold edge")
    if not row["RadiusRangeKnown"]:
        reasons.append("radius error not recorded")
    else:
        if row["RadiusLo"] < ROCKY[0]:
            reasons.append(f"radius range crosses {ROCKY[0]}")
        if row["RadiusHi"] > ROCKY[1]:
            reasons.append(f"radius range crosses {ROCKY[1]}")
    return tuple(reasons)


def tier(row: pd.Series) -> str:
    if row["IsControversial"]:
        return "Hold"
    if row["RadiusSource"] == "Estimated":
        return "Measure size first"
    if row["Reasons"]:
        return "Re-measure first"
    return "Observe now"


def candidates_of(joined: pd.DataFrame) -> pd.DataFrame:
    frame = with_zone_positions(with_ranges(joined[joined["IsBaselineCandidate"]]))
    frame = frame.assign(Reasons=frame.apply(remeasure_reasons, axis=1))
    frame = frame.assign(Tier=frame.apply(tier, axis=1))
    rows = list(frame.itertuples())
    frame = frame.assign(
        TierOrder=frame["Tier"].map(TIERS.index) + 1,
        ChanceInZone=[
            chance(
                row.Insolation,
                row.InsolationLower,
                row.InsolationUpper,
                row.StarlightRangeKnown,
                row.HZInnerFlux,
                row.HZOuterFlux,
            )
            for row in rows
        ],
        ChanceRocky=[
            chance(
                row.RadiusEarth,
                row.RadiusEarthLower,
                row.RadiusEarthUpper,
                row.RadiusRangeKnown,
                ROCKY[1],
                ROCKY[0],
            )
            for row in rows
        ],
    )
    frame = frame.sort_values(
        ["TierOrder", "EarthSimilarity", "PlanetName"], ascending=[True, False, True]
    )
    return frame.assign(ShortlistRank=range(1, len(frame) + 1)).reset_index(drop=True)


def read_starter() -> Starter:
    tables = {name: load(name) for name in STARTER_TABLES}
    joined = (
        tables["FactPlanet"]
        .merge(tables["DimStar"], on="StarKey", how="left")
        .merge(tables["DimDiscovery"], on="DiscoveryKey", how="left")
    )
    if not DAX_RESULTS.is_file():
        raise SystemExit(
            f"{DAX_RESULTS} is missing; open report/SecondEarth.pbip in Power BI Desktop, "
            "run checks/run_dax.ps1 and checks/write_results.py first."
        )
    dax = json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"]
    missing = [key for key in ("audit-rows", "audit-esi") if key not in dax]
    if missing:
        raise SystemExit(
            f"checks/dax-results.json has no {', '.join(missing)}; rerun checks/run_dax.ps1 "
            "and checks/write_results.py."
        )
    return Starter(tables, joined, candidates_of(joined), dax)


def grain(data: Starter) -> Section:
    t = data.tables
    planets, years = t["FactPlanet"], t["DimYear"]
    era = years.assign(Name=years["Era"].str.split(" (", regex=False).str[0])
    span = era.groupby("Name")["Year"].agg(["min", "max"])
    facts = [
        Fact(f"rows.{name}", f"{name} rows", len(frame)) for name, frame in t.items()
    ]
    facts += [
        Fact(
            "grain.planet",
            "FactPlanet has one row per planet (PlanetKey and PlanetName both unique)",
            planets["PlanetKey"].is_unique and planets["PlanetName"].is_unique,
        ),
        Fact(
            "grain.star",
            "DimStar has one row per star (StarKey unique)",
            t["DimStar"]["StarKey"].is_unique,
        ),
        Fact(
            "grain.stars_used",
            "Stars with at least one planet",
            int(planets["StarKey"].nunique()),
        ),
        Fact(
            "grain.discovery",
            "DimDiscovery has one row per method, facility and telescope",
            t["DimDiscovery"]["DiscoveryKey"].is_unique
            and not t["DimDiscovery"]
            .duplicated(["DiscoveryMethod", "Facility", "Telescope"])
            .any(),
        ),
        Fact(
            "grain.years",
            "DimYear years",
            f"{years['Year'].min()} to {years['Year'].max()}",
        ),
        Fact(
            "era.early_end",
            "Last year of Early ground surveys",
            str(span.loc["Early ground surveys", "max"]),
        ),
        Fact(
            "era.kepler",
            "Kepler era",
            f"{span.loc['Kepler era', 'min']} to {span.loc['Kepler era', 'max']}",
        ),
        Fact(
            "era.tess_start",
            "First year of the TESS era",
            str(span.loc["TESS era", "min"]),
        ),
        Fact(
            "grain.solar",
            "RefSolarSystem has one row per Solar System planet",
            t["RefSolarSystem"]["PlanetName"].is_unique,
        ),
        Fact(
            "grain.snapshot",
            "Snapshot dates in FactPlanet",
            tuple(sorted(str(day) for day in planets["SnapshotDate"].unique())),
        ),
    ]
    return Section(
        "Tables and grain",
        "One row of FactPlanet is one planet; the Solar System sits in its own table.",
        facts,
    )


def tmdl_blocks(path: Path, keyword: str) -> dict[str, dict[str, str]]:
    blocks: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        head = re.match(rf"^{keyword}\s+(\S+)", line)
        prop = re.match(r"^\t(\w+):\s*(.*)$", line)
        if head:
            current = blocks.setdefault(head.group(1), {})
        elif current is not None and prop:
            current[prop.group(1)] = prop.group(2).strip()
        elif line and not line.startswith("\t"):
            current = None
    return blocks


def column_ref(reference: str) -> tuple[str, str]:
    match = re.match(r"^('(?:[^']|'')*'|[^.]+)\.(.+)$", reference)
    if match is None:
        raise SystemExit(f"cannot read the TMDL column reference {reference!r}")
    return match.group(1).strip("'").replace("''", "'"), match.group(2).strip("'")


def starter_relationships() -> list[list[str]]:
    starter = set(STARTER_TABLES)
    found = []
    path = MODEL_DEFINITION / "relationships.tmdl"
    for properties in tmdl_blocks(path, "relationship").values():
        from_table, from_column = column_ref(properties["fromColumn"])
        to_table, to_column = column_ref(properties["toColumn"])
        to_starter = to_table in starter or to_table.startswith("LocalDateTable_")
        if from_table not in starter or not to_starter:
            continue
        both = properties.get("crossFilteringBehavior") == "bothDirections"
        cardinality = (
            properties.get("fromCardinality", "many"),
            properties.get("toCardinality", "one"),
        )
        found.append(
            [
                f"{from_table}[{from_column}]",
                f"{to_table}[{to_column}]",
                " to ".join(cardinality),
                "both ways" if both else "single, from the one side",
                properties.get("isActive", "true") != "false",
            ]
        )
    return sorted(found)


def starter_measures() -> tuple[str, ...]:
    measure = re.compile(r"^\tmeasure\s+('(?:[^']|'')*'|[^\s=]+)")
    found = []
    for name in STARTER_TABLES:
        path = MODEL_DEFINITION / "tables" / f"{name}.tmdl"
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            match = measure.match(line)
            if match:
                found.append(f"{name}[{match.group(1).strip(chr(39))}]")
    return tuple(found)


def model(data: Starter) -> Section:
    t = data.tables
    planets = t["FactPlanet"]
    relationships = starter_relationships()
    single = {
        (row[0], row[1])
        for row in relationships
        if row[2] == "many to one" and row[3] == "single, from the one side" and row[4]
    }
    expected = {
        ("FactPlanet[StarKey]", "DimStar[StarKey]"),
        ("FactPlanet[DiscoveryKey]", "DimDiscovery[DiscoveryKey]"),
        ("FactPlanet[DiscoveryYear]", "DimYear[Year]"),
    }
    model_text = (MODEL_DEFINITION / "model.tmdl").read_text(encoding="utf-8-sig")
    model_rows = data.dax["audit-rows"][0]
    facts = [
        Fact(
            "model.relationships",
            "Relationships among the starter's tables",
            len(relationships),
        ),
        Fact(
            "model.dimensions",
            "FactPlanet is many-to-one to DimStar, DimDiscovery and DimYear, "
            "filtered from the dimension",
            expected <= single,
        ),
        Fact(
            "model.auto_dates",
            "Desktop's auto date/time is on (model.tmdl)",
            "annotation __PBI_TimeIntelligenceEnabled = 1" in model_text,
        ),
        Fact("model.measures", "Measures on the starter's tables", starter_measures()),
        Fact(
            "solar.related",
            "RefSolarSystem takes part in a relationship",
            any("RefSolarSystem[" in row[0] + row[1] for row in relationships),
        ),
        Fact(
            "integrity.star",
            "FactPlanet rows whose StarKey is missing from DimStar",
            count(~planets["StarKey"].isin(t["DimStar"]["StarKey"])),
        ),
        Fact(
            "integrity.discovery",
            "FactPlanet rows whose DiscoveryKey is missing from DimDiscovery",
            count(~planets["DiscoveryKey"].isin(t["DimDiscovery"]["DiscoveryKey"])),
        ),
        Fact(
            "integrity.year",
            "FactPlanet rows whose DiscoveryYear is missing from DimYear",
            count(~planets["DiscoveryYear"].isin(t["DimYear"]["Year"])),
        ),
        Fact(
            "model.rows",
            "Every starter table has as many rows in the refreshed model as in its CSV",
            all(model_rows[name] == len(frame) for name, frame in t.items()),
            "checks/dax/audit-rows.dax",
        ),
    ]
    rows = [[name, len(frame), int(model_rows[name])] for name, frame in t.items()]
    return Section(
        "The starter model, from the TMDL",
        "Relationships among the starter's tables as "
        "`report/SecondEarth.SemanticModel/definition/relationships.tmdl` states them (TMDL "
        "leaves out the defaults: many to one, single direction, active), and the measures the "
        "starter's tables carry. Row counts in the model come from `checks/dax/audit-rows.dax` "
        "in the committed export.",
        facts,
        [
            table(
                ["From", "To", "Cardinality", "Filter direction", "Active"],
                relationships,
            ),
            table(["Table", "Rows in the CSV", "Rows in the model"], rows),
        ],
    )


def quirks(data: Starter) -> Section:
    planets, joined = data.tables["FactPlanet"], data.joined
    base = joined[joined["IsBaselineCandidate"]]
    columns = [column for frame in data.tables.values() for column in frame.columns]
    lower_columns = [column for column in planets.columns if column.endswith("Lower")]
    zero_error = (planets["InsolationLower"] == 0) & (planets["InsolationUpper"] == 0)
    ranged = with_ranges(joined)
    low_starlight = ranged[ranged["StarlightLo"] <= 0].sort_values("PlanetName")
    no_edges = ranged["StarlightLo"].notna() & (
        ranged["HZInnerFlux"].isna() | ranged["HZOuterFlux"].isna()
    )
    lower_limit = ranged[ranged["RadiusSource"] == "Lower limit"]
    lower_limit_ranged = lower_limit[
        lower_limit["RadiusLo"].notna() & lower_limit["RadiusHi"].notna()
    ].sort_values("PlanetName")
    transit = base["DiscoveryMethod"] == "Transit"
    measured = base["RadiusSource"] == "Measured"
    radial = base[base["DiscoveryMethod"] == "Radial Velocity"]
    status = planets["HZStatus"].value_counts()
    model_range = data.tables["DimStar"]["HZModelRange"].value_counts()
    facts = [
        Fact(
            "transit.field",
            "Columns whose name mentions transit, in all five tables",
            tuple(column for column in columns if "transit" in column.lower()),
        ),
        Fact("transit.baseline", "Baseline planets found by transit", count(transit)),
        Fact(
            "transit.same",
            "Those are exactly the baseline planets with a measured radius",
            bool((transit == measured).all()),
        ),
        Fact("rv.baseline", "Baseline planets found by radial velocity", len(radial)),
        Fact(
            "rv.estimated",
            "All of those have an estimated radius",
            bool((radial["RadiusSource"] == "Estimated").all()),
        ),
        Fact(
            "lower.radius",
            "RadiusEarthLower values below 0",
            count(planets["RadiusEarthLower"] < 0),
        ),
        Fact(
            "lower.starlight",
            "InsolationLower values below 0",
            count(planets["InsolationLower"] < 0),
        ),
        Fact(
            "lower.positive",
            "Values above 0 in any Lower column",
            sum(count(planets[column] > 0) for column in lower_columns),
        ),
        Fact(
            "starlight.zero_error",
            "Planets whose starlight error is given as 0 on both sides",
            count(zero_error),
        ),
        Fact(
            "starlight.zero_error_zero",
            "Of those, planets whose starlight is itself 0",
            count(zero_error & (planets["Insolation"] == 0)),
        ),
        Fact(
            "starlight.missing",
            "Planets with no starlight value",
            count(planets["Insolation"].isna()),
        ),
        Fact(
            "quirk.low_starlight",
            "Planets with a recorded starlight error whose lower bound is 0 or below",
            len(low_starlight),
        ),
        Fact("quirk.low_starlight_names", "Those planets", names(low_starlight)),
        Fact(
            "quirk.no_edges",
            "Planets with a recorded starlight range but no zone edges",
            count(no_edges),
        ),
        Fact("quirk.lower_limit", "Radii recorded as a lower limit", len(lower_limit)),
        Fact(
            "quirk.lower_limit_ranged",
            "Lower-limit radii that carry an error range",
            len(lower_limit_ranged),
        ),
        Fact("quirk.lower_limit_names", "Those planets", names(lower_limit_ranged)),
        Fact(
            "quirk.size_basis_none",
            'SizeBasis cells holding the text "None" (pandas reads them as missing by default)',
            count(planets["SizeBasis"] == "None"),
        ),
    ]
    facts += [
        Fact(f"hz.{name}", f"HZStatus {name}", int(status.get(name, 0)))
        for name in ("In zone", "Too hot", "Too cold", "Unknown")
    ]
    facts += [
        Fact(
            f"model_range.{name}",
            f"Stars with HZModelRange {name}",
            int(model_range.get(name, 0)),
        )
        for name in (
            "Within",
            "No star temperature",
            "Outside model range",
            "Extrapolated",
        )
    ]
    signs = [
        [
            column,
            count(planets[column] < 0),
            count(planets[column] == 0),
            count(planets[column] > 0),
            count(planets[column].isna()),
        ]
        for column in lower_columns
    ]
    return Section(
        "Fields and data quirks",
        "No column records whether a planet transits; only the discovery method hints at it. "
        "Every Lower error column holds negative numbers or 0, so every rule takes its "
        "absolute value.",
        facts,
        [table(["Lower column", "Below 0", "Exactly 0", "Above 0", "Missing"], signs)],
    )


def baseline(data: Starter) -> Section:
    joined, c = data.joined, data.candidates
    confidence = c["CandidateConfidence"].value_counts()
    disputed = c[c["IsControversial"]]
    extrapolated = c[c["HZModelRange"] == "Extrapolated"]
    spectral = c["SpectralClass"].value_counts()
    nearest = c.loc[c["DistanceLy"].idxmin()]
    farthest = c.loc[c["DistanceLy"].idxmax()]
    rule = (
        (joined["SizeClass"] == "Rocky")
        & (joined["HZStatus"] == "In zone")
        & joined["HZInnerFlux"].notna()
        & joined["HZOuterFlux"].notna()
    )
    facts = [
        Fact("baseline.count", "IsBaselineCandidate planets", len(c)),
        Fact(
            "baseline.rule",
            "Those are exactly the Rocky, In zone planets whose star has zone edges",
            bool((rule == joined["IsBaselineCandidate"]).all()),
        ),
    ]
    facts += [
        Fact(
            f"confidence.{grade}",
            f"CandidateConfidence {grade}",
            int(confidence.get(grade, 0)),
        )
        for grade in ("High", "Medium", "Low")
    ]
    facts += [
        Fact(
            "confidence.high_names",
            "The High planets",
            names(c[c["CandidateConfidence"] == "High"]),
        ),
        Fact(
            "confidence.outside",
            "Planets outside the baseline with a CandidateConfidence",
            count(
                joined["CandidateConfidence"].notna() & ~joined["IsBaselineCandidate"]
            ),
        ),
        Fact(
            "disputed.all",
            "Disputed planets (IsControversial) in all of FactPlanet",
            count(joined["IsControversial"]),
        ),
        Fact("disputed.names", "Disputed baseline planets", names(disputed)),
        Fact(
            "disputed.without",
            "Baseline planets without the disputed ones",
            len(c) - len(disputed),
        ),
        Fact(
            "extrapolated.names",
            "Baseline planets whose zone edges are extrapolated (HZModelRange Extrapolated)",
            names(extrapolated),
        ),
    ]
    facts += [
        Fact(
            f"spectral.{name}",
            f"Baseline planets around {name} stars",
            int(spectral.get(name, 0)),
        )
        for name in ("M", "K", "G")
    ]
    facts += [
        Fact(
            "distance.nearest",
            "Nearest baseline planet, light years",
            f"{nearest['PlanetName']}, {dec(nearest['DistanceLy'], 1)}",
        ),
        Fact(
            "distance.farthest",
            "Farthest baseline planet, light years",
            f"{farthest['PlanetName']}, {dec(farthest['DistanceLy'], 1)}",
        ),
        Fact(
            "missing.radius",
            "Missing reason: radius estimated from mass (RadiusSource Estimated)",
            count(c["RadiusSource"] == "Estimated"),
        ),
        Fact(
            "missing.starlight",
            "Missing reason: starlight error given as 0",
            count(
                c["InsolationLower"].notna()
                & c["InsolationUpper"].notna()
                & ((c["InsolationLower"] == 0) | (c["InsolationUpper"] == 0))
            ),
        ),
        Fact(
            "missing.msini",
            "Missing reason: mass only a minimum (MassType Msini)",
            count(c["MassType"] == "Msini"),
        ),
        Fact(
            "missing.mass_estimated",
            "Missing reason: mass estimated from radius (MassType M-R relationship)",
            count(c["MassType"] == "M-R relationship"),
        ),
        Fact(
            "missing.upper",
            "Missing reason: mass only an upper limit (MassSource Upper limit)",
            names(c[c["MassSource"] == "Upper limit"]),
        ),
        Fact(
            "missing.extrapolated",
            "Missing reason: zone edges extrapolated",
            len(extrapolated),
        ),
    ]
    return Section(
        f"The {len(c)} baseline candidates",
        "The organisers' IsBaselineCandidate column, its confidence grades and the counts "
        "behind the MissingReason table.",
        facts,
    )


def without_extrapolated(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[frame["HZModelRange"] != "Extrapolated"]


def whole_range(data: Starter) -> Section:
    c = data.candidates
    by_flags = c[
        (c["HZCertainty"] == "Entirely in zone")
        & (c["RockyCertainty"] == "Entirely rocky size")
    ]
    flags = by_flags[by_flags["RadiusSource"] == "Measured"]
    ranges = c[
        c["RadiusRangeKnown"]
        & c["StarlightRangeKnown"]
        & (c["RadiusLo"] >= ROCKY[0])
        & (c["RadiusHi"] <= ROCKY[1])
        & (c["ZonePosHot"] >= 0)
        & (c["ZonePosCold"] <= 1)
    ]
    facts = [
        Fact(
            "whole.flags_any",
            "Whole range in zone and rocky by the organisers' flags "
            "(HZCertainty and RockyCertainty both Entirely)",
            len(by_flags),
        ),
        Fact(
            "whole.flags_estimated",
            "Of those, radius estimated (no error range, so they pass by default)",
            count(by_flags["RadiusSource"] == "Estimated"),
        ),
        Fact("whole.flags", "By the flags, with a measured radius", len(flags)),
        Fact("whole.flags_names", "Those planets", names(flags)),
        Fact(
            "whole.flags_no_trappist",
            "The same without the extrapolated TRAPPIST-1 planets",
            len(without_extrapolated(flags)),
        ),
        Fact(
            "whole.ranges",
            "Whole range in zone and rocky by the range columns "
            "(both ranges recorded and inside the limits)",
            len(ranges),
        ),
        Fact("whole.ranges_names", "Those planets", names(ranges)),
        Fact(
            "whole.ranges_no_trappist",
            "The same without the extrapolated TRAPPIST-1 planets",
            len(without_extrapolated(ranges)),
        ),
        Fact(
            "whole.kepler62f",
            "Kepler-62 f counts by the flags but not by the ranges "
            "(its starlight error is given as 0)",
            "Kepler-62 f" in names(flags) and "Kepler-62 f" not in names(ranges),
        ),
    ]
    return Section(
        "Whole-range counts",
        "Planets whose whole one-sigma range is rocky-sized and in their zone, counted two "
        f"ways. The radius range runs from RadiusEarth minus the absolute lower error to "
        f"RadiusEarth plus the upper error and must lie inside {ROCKY[0]} to {ROCKY[1]}. The "
        "starlight range is built the same way from Insolation and must lie inside the star's "
        "HZOuterFlux to HZInnerFlux. A missing error or one given as 0 leaves no positive "
        "range, and an estimated radius never has one.",
        facts,
    )


def tiers(data: Starter) -> Section:
    c = data.candidates
    by_tier = c["Tier"].value_counts()
    next_four = c[c["ShortlistRank"].between(2, 5)]
    ties = c.groupby("EarthSimilarity").filter(lambda group: len(group) > 1)
    split = tuple(
        dec(value, 3)
        for value, group in ties.groupby("EarthSimilarity")
        if group["Tier"].nunique() == len(group)
    )

    def row_of(name: str) -> pd.Series:
        return c[c["PlanetName"] == name].iloc[0]

    def chance_text(value: float) -> str:
        return "none" if pd.isna(value) else f"{dec(value, 3)} ({percent(value)})"

    first = row_of(OBSERVE[0])
    too_cold = below(
        first["HZOuterFlux"],
        first["Insolation"],
        abs(first["InsolationLower"]),
        abs(first["InsolationUpper"]),
    )
    partly = c[c["HZCertainty"] == "Partly in zone"]["ChanceInZone"].dropna()
    chances = pd.concat([c["ChanceInZone"], c["ChanceRocky"]]).dropna()
    facts = [
        Fact(f"tier.{name}", f"{name} planets", int(by_tier.get(name, 0)))
        for name in TIERS
    ]
    facts += [
        Fact("tier.observe_names", "Observe now", names(c[c["Tier"] == "Observe now"])),
        Fact("tier.hold_names", "Hold", names(c[c["Tier"] == "Hold"])),
        Fact("rank.first", "ShortlistRank 1", str(c.iloc[0]["PlanetName"])),
        Fact(
            "rank.trappist_next_four",
            "TRAPPIST-1 planets among ranks 2 to 5",
            count(next_four["HZModelRange"] == "Extrapolated"),
        ),
        Fact(
            "rank.ties",
            "Earth Similarity values shared by two or more candidates",
            tuple(dec(value, 3) for value in sorted(ties["EarthSimilarity"].unique())),
        ),
        Fact(
            "rank.split_ties",
            "Shared values whose planets all fall in different tiers",
            split,
        ),
    ]
    facts += [
        Fact(f"reason.{name}", f"{name}'s Re-measure rules", row_of(name)["Reasons"])
        for name in ("Kepler-1652 b", "TOI-700 d")
    ]
    facts += [
        Fact(
            f"chance.{name}",
            f"ChanceInZone, {name}",
            chance_text(row_of(name)["ChanceInZone"]),
        )
        for name in ("Kepler-1649 c", "TOI-700 d", "Kepler-62 f")
    ]
    facts += [
        Fact(
            "chance.toi700d_exact",
            "ChanceInZone, TOI-700 d, to 6 decimals",
            dec(row_of("TOI-700 d")["ChanceInZone"], 6),
        ),
        Fact(
            "chance.kepler1649c_cold",
            f"Chance {first['PlanetName']} is too cold (starlight below its cold edge)",
            percent(too_cold),
        ),
        Fact(
            "chance.partly",
            "Partly in zone candidates with a ChanceInZone, and its range",
            f"{len(partly)}, from {percent(partly.min())} to {percent(partly.max())}",
        ),
        Fact(
            "chance.no_rocky",
            "Candidates with no ChanceRocky",
            count(c["ChanceRocky"].isna()),
        ),
        Fact(
            "chance.in_unit",
            "Every chance lies between 0 and 1",
            bool(chances.between(0, 1).all()),
        ),
    ]
    return Section(
        "Tiers, rank and chances",
        "Tiers follow architecture.md's ActionTier rule, first match wins: Hold (disputed), "
        "Measure size first (radius estimated), Re-measure first (a starlight range past a "
        f"zone edge, a radius range past {ROCKY[0]} or {ROCKY[1]}, or an error missing or given as 0), "
        "else Observe now. ShortlistRank orders by tier, then Earth Similarity descending, then "
        "name. Chances use the split normal of 0008 on the one-sigma errors.",
        facts,
    )


def definitions(data: Starter) -> Section:
    c = data.candidates
    flags = c[
        (c["HZCertainty"] == "Entirely in zone")
        & (c["RockyCertainty"] == "Entirely rocky size")
        & (c["RadiusSource"] == "Measured")
    ]
    sets = {
        "Action tiers": (c, "ShortlistRank"),
        "Tiers without disputed": (c[~c["IsControversial"]], "ShortlistRank"),
        "Organisers' certainty flags with a measured radius": (
            flags,
            "EarthSimilarity",
        ),
        "The same without TRAPPIST-1": (without_extrapolated(flags), "EarthSimilarity"),
        "Earth Similarity alone": (c, "EarthSimilarity"),
    }
    ranks = {
        name: frame.set_index("PlanetName")[order]
        .rank(method="min", ascending=order == "ShortlistRank")
        .astype(int)
        for name, (frame, order) in sets.items()
    }
    first = str(c.iloc[0]["PlanetName"])
    leads = sum(1 for rank in ranks.values() if rank.get(first) == 1)
    esi = ranks["Earth Similarity alone"]
    top = {planet for rank in ranks.values() for planet in rank[rank <= 3].index}
    matrix = tuple(name for name in names(c) if name in top)
    facts = [
        Fact(f"def.{name}", f"{name}: planets", len(frame))
        for name, (frame, _) in sets.items()
    ]
    facts += [
        Fact(
            "def.first_count",
            f"Definitions under which {first} ranks first",
            f"{leads} of {len(sets)}",
        ),
        Fact(
            "def.esi_first",
            "First under Earth Similarity alone",
            str(esi[esi == 1].index[0]),
        ),
        Fact(
            "def.esi_second",
            "Sharing rank 2 under Earth Similarity alone",
            tuple(str(name) for name in esi[esi == 2].index),
        ),
        Fact(
            "def.matrix",
            "Planets ranked 1 to 3 under at least one definition (the matrix rows)",
            matrix,
        ),
    ]
    grid = [
        [name]
        + [int(rank[name]) if name in rank.index else "out" for rank in ranks.values()]
        for name in matrix
    ]
    return Section(
        "Definitions",
        "The five definitions of The Evidence. The two tier definitions rank by "
        "ShortlistRank; the others rank by Earth Similarity descending, and ties share a rank.",
        facts,
        [table(["Planet", *sets], grid)],
    )


def funnel(data: Starter) -> Section:
    planets = data.joined
    size = planets["SizeClass"]
    rocky = planets[size == "Rocky"]
    zone = rocky["HZStatus"]
    in_zone = rocky[zone == "In zone"]
    kept = in_zone[in_zone["StarTempK"].between(*STAR_TEMP)]
    unknown_zone = rocky[(zone == "Unknown") | zone.isna()]
    out_of_range = unknown_zone[
        unknown_zone["StarTempK"].notna()
        & ~unknown_zone["StarTempK"].between(*STAR_TEMP)
    ].sort_values("PlanetName")
    band = f"{STAR_TEMP[0]:,} to {STAR_TEMP[1]:,} K"
    dropped = [
        Fact(
            "funnel.not_rocky",
            "Dropped: not rocky-sized",
            count(size.notna() & ~size.isin(["Rocky", "Unknown"])),
        ),
        Fact(
            "funnel.size_unknown",
            "Dropped: size unknown",
            count(size.isna() | (size == "Unknown")),
        ),
        Fact("funnel.too_hot", "Dropped: too hot", count(zone == "Too hot")),
        Fact("funnel.too_cold", "Dropped: too cold", count(zone == "Too cold")),
        Fact("funnel.zone_unknown", "Dropped: zone unknown", len(unknown_zone)),
        Fact(
            "funnel.star_out", f"Dropped: star outside {band}", len(in_zone) - len(kept)
        ),
    ]
    total_dropped = sum(fact.value for fact in dropped)
    facts = [
        Fact("funnel.all", "All planets", len(planets)),
        Fact("funnel.rocky", "Rocky-sized (SizeClass Rocky)", len(rocky)),
        Fact("funnel.zone", "Of those, in their zone (HZStatus In zone)", len(in_zone)),
        Fact("funnel.star", f"Of those, star {band}", len(kept)),
        *dropped,
        Fact(
            "funnel.koi55",
            f"Zone-unknown rocky planets whose star's temperature lies outside {band}",
            names(out_of_range),
        ),
        Fact("funnel.dropped", "Dropped in all", total_dropped),
        Fact("funnel.total", "Dropped plus kept", total_dropped + len(kept)),
        Fact(
            "funnel.any_size",
            "In their zone at any size",
            count(planets["HZStatus"] == "In zone"),
        ),
        Fact(
            "funnel.baseline",
            "The kept planets are exactly the baseline candidates",
            set(names(kept)) == set(names(data.candidates)),
        ),
    ]
    return Section(
        "The nested funnel",
        "Each stage is a subset of the one before, by SizeClass, HZStatus and the star's "
        "temperature.",
        facts,
    )


def census(data: Starter) -> Section:
    planets = data.joined
    method = planets["DiscoveryMethod"].value_counts()
    main = ("Transit", "Radial Velocity", "Microlensing", "Imaging")
    period, radius = (
        planets["OrbitalPeriodDays"].notna(),
        planets["RadiusEarth"].notna(),
    )
    facts = [
        Fact(
            "census.transit_share",
            "Share of planets found by transit",
            percent(method["Transit"] / len(planets)),
        ),
    ]
    facts += [
        Fact(f"method.{name}", f"Found by {name}", int(method[name])) for name in main
    ]
    facts += [
        Fact(
            "method.others",
            "Found by the other methods",
            int(method.drop(list(main)).sum()),
        ),
        Fact(
            "census.plotted",
            "Planets with both a period and a radius (plotted on period against radius)",
            count(period & radius),
        ),
        Fact(
            "census.no_period",
            "Not plotted: no period, radius known",
            count(~period & radius),
        ),
        Fact(
            "census.no_radius",
            "Not plotted: no radius, period known",
            count(period & ~radius),
        ),
        Fact("census.neither", "Not plotted: neither", count(~period & ~radius)),
        Fact("census.not_plotted", "Not plotted in all", count(~(period & radius))),
    ]
    return Section(
        "Census numbers",
        "Discovery methods and the period against radius plot.",
        facts,
    )


def solar_system(data: Starter) -> Section:
    solar = data.tables["RefSolarSystem"].sort_values("OrbitDistanceAU")
    planet = {
        name: solar[solar["PlanetName"] == name].iloc[0]
        for name in ("Venus", "Earth", "Mars")
    }
    inner = solar["HZInnerFlux"].unique()
    outer = solar["HZOuterFlux"].unique()
    r_in, r_out = math.sqrt(1 / inner[0]), math.sqrt(1 / outer[0])

    def orbit(position: float) -> float:
        return r_in * (r_out / r_in) ** position

    formula = earth_similarity(solar["RadiusEarth"], solar["Insolation"])
    in_fact = set(solar["PlanetName"]) & set(data.tables["FactPlanet"]["PlanetName"])
    facts = [
        Fact(
            "solar.in_fact",
            "Solar System planet names that also appear in FactPlanet",
            tuple(sorted(in_fact)),
        ),
        Fact(
            "solar.inner",
            "HZInnerFlux on every row (hot edge)",
            ", ".join(dec(value, 3) for value in inner),
        ),
        Fact(
            "solar.outer",
            "HZOuterFlux on every row (cold edge)",
            ", ".join(dec(value, 3) for value in outer),
        ),
    ]
    facts += [
        Fact(
            f"solar.{name}_esi",
            f"{name}'s EarthSimilarity",
            dec(planet[name]["EarthSimilarity"], 3),
        )
        for name in ("Earth", "Venus")
    ]
    facts += [
        Fact(
            "solar.formula",
            f"Rows whose stored EarthSimilarity the formula reproduces within {ESI_TOLERANCE}",
            count((formula - solar["EarthSimilarity"]).abs() <= ESI_TOLERANCE),
        ),
    ]
    facts += [
        Fact(
            f"solar.{name}_pos",
            f"{name}'s HZPosition",
            dec(planet[name]["HZPosition"], 2),
        )
        for name in ("Earth", "Mars")
    ]
    facts += [
        Fact(
            "solar.r_in",
            "Zone inner edge for the Sun, SQRT(1 / HZInnerFlux), AU",
            dec(r_in, 3),
        ),
        Fact(
            "solar.r_out",
            "Zone outer edge for the Sun, SQRT(1 / HZOuterFlux), AU",
            dec(r_out, 3),
        ),
    ]
    facts += [
        Fact(
            f"solar.{name}_au",
            f"{name}'s orbit placed from its HZPosition, AU",
            dec(orbit(planet[name]["HZPosition"]), 3),
        )
        for name in ("Earth", "Mars")
    ]
    facts += [
        Fact(
            "solar.within",
            f"Both land within {ORBIT_TOLERANCE} AU of their OrbitDistanceAU",
            all(
                abs(orbit(planet[name]["HZPosition"]) - planet[name]["OrbitDistanceAU"])
                <= ORBIT_TOLERANCE
                for name in ("Earth", "Mars")
            ),
        ),
    ]
    rows = [
        [
            row.PlanetName,
            dec(row.OrbitDistanceAU, 3),
            dec(row.RadiusEarth, 3),
            dec(row.Insolation, 4),
            row.HZStatus,
            dec(row.HZPosition, 3),
            dec(row.EarthSimilarity, 3),
            bool(row.IsBaselineCandidate),
        ]
        for row in solar.itertuples()
    ]
    header = ["Planet", "Orbit, AU", "Radius", "Starlight", "HZStatus", "HZPosition"]
    return Section(
        "Solar System rows",
        "RefSolarSystem holds the Solar System's eight planets and takes part in no "
        "relationship, so they never inflate a planet count.",
        facts,
        [table([*header, "EarthSimilarity", "IsBaselineCandidate"], rows)],
    )


def esi_parity(data: Starter) -> tuple[Section, dict[str, int]]:
    planets = data.tables["FactPlanet"]
    has_score = planets["EarthSimilarity"].notna()
    both = planets["RadiusEarth"].notna() & planets["Insolation"].notna()
    stored = planets[has_score].set_index("PlanetKey")["EarthSimilarity"]
    pandas_esi = pd.Series({row["key"]: row["esi"] for row in audit_esi()}, dtype=float)
    dax_esi = pd.Series(
        {row["key"]: row["esi"] for row in data.dax["audit-esi"]}, dtype=float
    )
    stray = len(set(dax_esi.index) - set(stored.index))
    dax_esi = dax_esi.reindex(stored.index)
    pandas_esi = pandas_esi.reindex(stored.index)
    absent = count(dax_esi.isna()) + stray
    pandas_gap = (pandas_esi - stored).abs()
    dax_gap = (dax_esi - stored).abs()
    parity = [
        math.isclose(a, b, rel_tol=PARITY_TOLERANCE, abs_tol=PARITY_TOLERANCE)
        for a, b in zip(dax_esi, pandas_esi, strict=True)
    ]
    mismatches = {
        "pandas against the stored column": count(~(pandas_gap <= ESI_TOLERANCE)),
        "DAX against the stored column": count(~(dax_gap <= ESI_TOLERANCE)) + stray,
        "DAX against pandas": parity.count(False) + stray,
    }
    query = "checks/dax/audit-esi.dax"
    facts = [
        Fact("esi.scored", "Scored planets (EarthSimilarity not blank)", len(stored)),
        Fact(
            "esi.both", "Planets with both a radius and a starlight value", count(both)
        ),
        Fact(
            "esi.scored_without",
            "Scored planets missing a radius or a starlight value",
            count(has_score & ~both),
        ),
        Fact(
            "esi.unscored_with",
            "Planets with both values but no score",
            count(both & ~has_score),
        ),
        Fact(
            "esi.exported", "Rows in the DAX export", len(data.dax["audit-esi"]), query
        ),
        Fact(
            "esi.keys",
            "Scored planets missing from the export, or exported but not scored",
            absent,
            query,
        ),
        Fact(
            "esi.pandas",
            f"Mismatches, pandas against the stored column (more than {ESI_TOLERANCE} apart)",
            mismatches["pandas against the stored column"],
        ),
        Fact(
            "esi.pandas_gap",
            "Largest gap, pandas against the stored column",
            dec(pandas_gap.max(), 7),
        ),
        Fact(
            "esi.dax",
            f"Mismatches, DAX against the stored column (more than {ESI_TOLERANCE} apart)",
            mismatches["DAX against the stored column"],
            query,
        ),
        Fact(
            "esi.dax_rounded",
            "DAX values that equal the stored value once rounded to 3 decimals",
            count(dax_esi.round(3) == stored),
            query,
        ),
        Fact(
            "esi.parity",
            f"Mismatches, DAX against pandas (more than {sci(PARITY_TOLERANCE)} apart)",
            mismatches["DAX against pandas"],
            query,
        ),
        Fact(
            "esi.parity_gap",
            f"DAX and pandas agree on every planet within {sci(FLOAT_NOISE)}",
            bool(((dax_esi - pandas_esi).abs() <= FLOAT_NOISE).all()),
            query,
        ),
    ]
    section = Section(
        "Earth Similarity parity",
        "The formula is the one the starter's Data Dictionary publishes, 1 - SQRT(0.5 x "
        "(((R - 1) / (R + 1))^2 + ((S - 1) / (S + 1))^2)), with R = RadiusEarth and "
        "S = Insolation. `checks/dax/audit-esi.dax` evaluates it, unrounded, for every scored "
        "planet in the refreshed model; `recount.audit_esi()` computes it in pandas from the "
        "CSVs; this audit compares both with the starter's EarthSimilarity column. The starter "
        "stores the score rounded to 3 decimals, so a faithful reproduction lies within half a "
        f"unit of the third decimal of the stored value. That makes {ESI_TOLERANCE} the "
        "tolerance against the stored column; a wider gap would mean a different formula. DAX "
        "and pandas compute the same unrounded doubles, so they are held to "
        f"{sci(PARITY_TOLERANCE)}, the tolerance `checks/test_recount.py` applies to every "
        "registered number.",
        facts,
    )
    return section, mismatches


def candidate_table(data: Starter) -> Section:
    c = data.candidates

    def span(
        value: float,
        low: float,
        high: float,
        known: bool,
        unknown: str = "range unknown",
    ) -> str:
        if not known:
            return f"{dec(value, 3)} ({unknown})"
        return f"{dec(value, 3)} ({dec(low, 3)} to {dec(high, 3)})"

    def chance_cell(value: float, unknown: str = "range unknown") -> str:
        return unknown if pd.isna(value) else f"{dec(value, 3)} ({percent(value)})"

    rows = [
        [
            int(row["ShortlistRank"]),
            row["PlanetName"],
            row["Tier"],
            dec(row["EarthSimilarity"], 3),
            span(
                row["RadiusEarth"],
                row["RadiusLo"],
                row["RadiusHi"],
                row["RadiusRangeKnown"],
            ),
            span(
                row["Insolation"],
                row["StarlightLo"],
                row["StarlightHi"],
                row["StarlightRangeKnown"],
                "error given as 0"
                if has_zero_starlight_error(row)
                else "error not recorded",
            ),
            f"{dec(row['HZOuterFlux'], 3)} to {dec(row['HZInnerFlux'], 3)}",
            chance_cell(
                row["ChanceInZone"],
                "error given as 0"
                if has_zero_starlight_error(row)
                else "error not recorded",
            ),
            chance_cell(row["ChanceRocky"]),
            ", ".join(row["Reasons"]) if row["Tier"] == "Re-measure first" else "",
            row["CandidateConfidence"],
            row["HZModelRange"],
            row["SpectralClass"],
            dec(row["DistanceLy"], 1),
        ]
        for _, row in c.iterrows()
    ]
    header = ["Rank", "Planet", "Tier", "Earth Similarity", "Radius", "Starlight"]
    header += ["Zone edges", "Chance in zone", "Chance rocky", "Re-measure rules"]
    header += ["Confidence", "Zone model", "Class", "Light years"]
    return Section(
        f"The {len(c)} candidates as the tiers rank them",
        "Radius and starlight are relative to Earth, each with its one-sigma range; zone edges "
        "run from the cold edge (HZOuterFlux) to the hot edge (HZInnerFlux).",
        [],
        [table(header, rows)],
    )


SECTIONS = (
    grain,
    model,
    quirks,
    baseline,
    whole_range,
    tiers,
    definitions,
    funnel,
    census,
    solar_system,
)


def audit() -> Audit:
    data = read_starter()
    sections = []
    for build in SECTIONS:
        section = build(data)
        section.producer = build.__name__
        sections.append(section)
    parity, mismatches = esi_parity(data)
    parity.producer = esi_parity.__name__
    candidates = candidate_table(data)
    candidates.producer = candidate_table.__name__
    sections += [parity, candidates]
    keys = [fact.key for section in sections for fact in section.facts]
    if len(keys) != len(set(keys)):
        raise SystemExit("two audit facts share a key")
    unknown = sorted(set(PLANNED) - set(keys))
    if unknown:
        raise SystemExit(
            f"PLANNED names facts the audit does not produce: {', '.join(unknown)}"
        )
    return Audit(sections, mismatches, csv_hash())


def disagreements(report: Audit) -> list[tuple[Fact, object, str]]:
    found = [
        (fact, *PLANNED[fact.key])
        for section in report.sections
        for fact in section.facts
        if fact.key in PLANNED and not agrees(fact.value, PLANNED[fact.key][0])
    ]
    flagged = {fact.key for fact, _, _ in found}
    if flagged != set(NOTES):
        raise SystemExit(
            "NOTES must explain exactly the disagreements: "
            f"unexplained {sorted(flagged - set(NOTES))}, stale {sorted(set(NOTES) - flagged)}"
        )
    return found


def render(report: Audit) -> str:
    found = disagreements(report)
    rerun = (
        "Written by `checks/audit.py`; do not edit it by hand. Rerun it with "
        "`uv run python checks/audit.py`. `checks/test_audit.py` fails while this file differs "
        "from a fresh run, and while the Earth Similarity parity shows any mismatch."
    )
    inputs = (
        "Inputs: the organisers' starter CSVs in `data/starter/earth2_csv/` (SHA-256 "
        f"`{report.csv_hash}`, the `csv_hash()` of `checks/recount.py`), the TMDL in "
        "`report/SecondEarth.SemanticModel/definition/`, and the committed DAX export "
        "`checks/dax-results.json`, whose model hash `checks/test_recount.py` checks."
    )
    reading = (
        "Each table gives the audited value, the expected figure where one was written down "
        "(in docs/decisions/architecture.md, a decision record, the starter's Data Dictionary, "
        "or the starter CSV profile), and what produced the audited value: a function in "
        "`checks/audit.py`, or a query in `checks/dax/` compared in that section's function. "
        f"{len(found)} early figures differed from the raw CSVs; each is explained under "
        "Notes on early figures."
    )
    lines = ["# Data audit", "", rerun, "", inputs, "", reading]
    for section in report.sections:
        lines += ["", f"## {section.title}", "", section.intro]
        if section.facts:
            rows = []
            for fact in section.facts:
                planned = "none written"
                if fact.key in PLANNED:
                    value, source = PLANNED[fact.key]
                    verdict = "agrees" if agrees(fact.value, value) else "differs"
                    planned = f"{show(value)} ({source}; {verdict})"
                producer = f"`{section.producer}()`"
                if fact.query:
                    producer = f"`{fact.query}`, compared in {producer}"
                rows.append([fact.label, fact.value, planned, producer])
            lines += ["", table(["What", "Audited", "Expected", "Produced by"], rows)]
        for extra in section.tables:
            lines += ["", f"Produced by `{section.producer}()`:", "", extra]
    lines += ["", "## Notes on early figures", ""]
    if not found:
        lines.append("None.")
    for fact, planned, source in found:
        lines.append(
            f"- {fact.label}: initial figure {show(planned)} in {source}, audited "
            f"{show(fact.value)}. {NOTES[fact.key]}"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    AUDIT_DOC.write_text(render(audit()), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
