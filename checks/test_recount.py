import json
import math

import duckdb
import pytest
from recount import (
    CHECKS,
    RECOUNT_RESULTS,
    ROCKY_MAX,
    ROCKY_MIN,
    STAR_TEMP,
    recount,
    registry_entries,
    sanity_funnel,
    starter_dir,
    tier_counts,
)
from test_report_lint import pages
from write_results import DAX_RESULTS, model_hash

DAX_QUERIES = CHECKS / "dax"
FUNNEL_SQL = """
WITH planet AS (
    SELECT
        p.SizeClass,
        p.HZStatus,
        p.SizeClass = 'Rocky' AS rocky,
        p.HZStatus = 'In zone' AS in_zone,
        coalesce(s.StarTempK BETWEEN $star_min AND $star_max, false) AS star_in_range
    FROM FactPlanet AS p
    LEFT JOIN DimStar AS s USING (StarKey)
)
SELECT
    count(*) AS all_planets,
    count(*) FILTER (rocky) AS rocky_sized,
    count(*) FILTER (in_zone) AS in_zone_any_size,
    count(*) FILTER (rocky AND in_zone) AS rocky_in_zone,
    count(*) FILTER (rocky AND in_zone AND star_in_range) AS kept,
    count(*) FILTER (SizeClass NOT IN ('Rocky', 'Unknown')) AS not_rocky_sized,
    count(*) FILTER (SizeClass = 'Unknown') AS size_unknown,
    count(*) FILTER (rocky AND HZStatus = 'Too hot') AS too_hot,
    count(*) FILTER (rocky AND HZStatus = 'Too cold') AS too_cold,
    count(*) FILTER (rocky AND HZStatus = 'Unknown') AS zone_unknown,
    count(*) FILTER (rocky AND in_zone AND NOT star_in_range) AS star_out_of_range,
    count(*) FILTER (NOT (rocky AND in_zone AND star_in_range)) AS dropped
FROM planet
"""
TIER_SQL = """
WITH candidate AS (
    SELECT
        p.IsControversial,
        p.RadiusSource,
        p.RadiusEarth AS radius,
        p.RadiusEarth - abs(p.RadiusEarthLower) AS radius_lo,
        p.RadiusEarth + p.RadiusEarthUpper AS radius_hi,
        p.Insolation AS starlight,
        CASE WHEN p.InsolationLower <> 0 AND p.InsolationUpper <> 0
            THEN p.Insolation - abs(p.InsolationLower) END AS starlight_lo,
        CASE WHEN p.InsolationLower <> 0 AND p.InsolationUpper <> 0
            THEN p.Insolation + p.InsolationUpper END AS starlight_hi,
        s.HZInnerFlux AS hot_edge,
        s.HZOuterFlux AS cold_edge
    FROM FactPlanet AS p
    LEFT JOIN DimStar AS s USING (StarKey)
    WHERE p.IsBaselineCandidate
),
known AS (
    SELECT
        *,
        coalesce(
            RadiusSource <> 'Estimated' AND radius_lo <> radius AND radius_hi <> radius,
            false
        ) AS radius_known,
        coalesce(starlight_lo <> starlight AND starlight_hi <> starlight, false)
            AS starlight_known
    FROM candidate
)
SELECT
    CASE
        WHEN IsControversial THEN 'Hold'
        WHEN RadiusSource = 'Estimated' THEN 'Measure size first'
        WHEN NOT starlight_known
            OR NOT radius_known
            OR starlight_hi > hot_edge
            OR starlight_lo < cold_edge
            OR (radius_lo < $rocky_min AND $rocky_min < radius_hi)
            OR (radius_lo < $rocky_max AND $rocky_max < radius_hi)
            THEN 'Re-measure first'
        ELSE 'Observe now'
    END AS tier,
    count(*) AS planets
FROM known
GROUP BY tier
"""

SOLAR_SYSTEM = [
    {"PlanetName": "Earth", "EarthSimilarity": 1.0},
    {"PlanetName": "Venus", "EarthSimilarity": 0.778},
]
FUNNEL = {
    "all_planets": 6470,
    "rocky_sized": 1207,
    "in_zone_any_size": 188,
    "rocky_in_zone": 21,
    "kept": 21,
    "not_rocky_sized": 5256,
    "size_unknown": 7,
    "too_hot": 1103,
    "too_cold": 3,
    "zone_unknown": 80,
    "star_out_of_range": 0,
    "dropped": 6449,
}
DROPPED_REASONS = (
    "not_rocky_sized",
    "size_unknown",
    "too_hot",
    "too_cold",
    "zone_unknown",
    "star_out_of_range",
)
REFRESH = (
    "Refresh checks/dax-results.json by opening report/SecondEarth.pbip in Power BI Desktop, "
    "running `powershell -NoProfile -ExecutionPolicy Bypass -File checks/run_dax.ps1 -OutDir <dir>`, "
    "then `uv run python checks/write_results.py <dir>` and committing the file."
)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def same_value(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    numbers = (int, float)
    if isinstance(left, numbers) and isinstance(right, numbers):
        return math.isclose(left, right, rel_tol=1e-9, abs_tol=1e-9)
    return left == right


def duckdb_counts() -> dict:
    """The headline counts from DuckDB's own CSV reader and SQL, with no pandas in between."""
    with duckdb.connect() as connection:
        for table in ("FactPlanet", "DimStar"):
            path = starter_dir() / f"{table}.csv"
            connection.read_csv(str(path)).create_view(table)
        cursor = connection.execute(
            FUNNEL_SQL, {"star_min": STAR_TEMP[0], "star_max": STAR_TEMP[1]}
        )
        names = [column[0] for column in cursor.description]
        funnel = dict(zip(names, cursor.fetchone(), strict=True))
        tiers = connection.execute(
            TIER_SQL, {"rocky_min": ROCKY_MIN, "rocky_max": ROCKY_MAX}
        ).fetchall()
    return {**funnel, **dict(tiers)}


def pandas_counts() -> dict:
    [funnel] = sanity_funnel()
    return {**funnel, **{row["ActionTier"]: row["planets"] for row in tier_counts()}}


def same_rows(left, right):
    return len(left) == len(right) and all(
        a.keys() == b.keys() and all(same_value(a[key], b[key]) for key in a)
        for a, b in zip(left, right)
    )


def test_a_bool_never_matches_a_number():
    pairs = ((True, 1), (1, True), (False, 0), (0.0, False), (True, 1.0))
    assert not [pair for pair in pairs if same_value(*pair)]
    assert same_value(True, True) and not same_value(True, False)


def test_every_registered_query_file_exists():
    missing = [
        f"{entry['id']}: checks/dax/{entry['dax']}"
        for entry in registry_entries()
        if not (DAX_QUERIES / entry["dax"]).is_file()
    ]
    assert not missing, (
        "checks/numbers/ names query files missing from checks/dax:\n"
        + "\n".join(missing)
    )


def test_every_registered_visual_exists():
    present = {
        f"{page['name']}/{load(path)['name']}"
        for folder, page in pages()
        for path in folder.glob("visuals/*/visual.json")
    }
    stale = [
        f"{entry['id']}: {entry['visual']}"
        for entry in registry_entries()
        if entry["visual"] and entry["visual"] not in present
    ]
    assert not stale, (
        "checks/numbers/ names a page or visual that does not exist:\n"
        + "\n".join(stale)
    )


def test_dax_results_carry_the_current_model_hash():
    assert DAX_RESULTS.is_file(), f"checks/dax-results.json is missing. {REFRESH}"
    exported = load(DAX_RESULTS)["model_hash"]
    current = model_hash()
    assert exported == current, (
        f"checks/dax-results.json is stale: exported from model {exported[:12]}, "
        f"the TMDL is now {current[:12]}. {REFRESH}"
    )


def mismatches(dax: dict, counted: dict, keys: list[str]) -> list[str]:
    found = []
    for key in keys:
        if key not in dax or key not in counted:
            found.append(
                f"{key}: missing from {'dax' if key not in dax else 'recount'} results"
            )
        elif not same_rows(dax[key], counted[key]):
            found.append(f"{key}: DAX {dax[key]} but recount {counted[key]}")
    return found


def test_every_registered_number_matches_the_recount():
    assert DAX_RESULTS.is_file(), f"checks/dax-results.json is missing. {REFRESH}"
    dax = load(DAX_RESULTS)["results"]
    counted = load(RECOUNT_RESULTS)["results"]
    found = mismatches(dax, counted, [entry["id"] for entry in registry_entries()])
    assert not found, "\n".join(found)


def test_registry_check_fails_a_planted_change_to_an_export():
    dax = load(DAX_RESULTS)["results"]
    counted = load(RECOUNT_RESULTS)["results"]
    assert mismatches(dax, counted, ["three-tests-header"]) == []
    [row] = dax["three-tests-header"]
    planted = [row | {"title": row["title"].replace(" 21", " 22")}]
    assert mismatches(
        {"three-tests-header": planted}, counted, ["three-tests-header"]
    ) == [
        f"three-tests-header: DAX {planted} but recount {counted['three-tests-header']}"
    ]


def test_registry_ids_are_unique_across_the_page_files():
    ids = [entry["id"] for entry in registry_entries()]
    repeated = sorted({query for query in ids if ids.count(query) > 1})
    assert not repeated, f"ids registered more than once in checks/numbers/: {repeated}"


def test_every_entry_with_a_visual_lists_the_exported_fields_it_shows():
    exported = load(DAX_RESULTS)["results"]
    wrong = []
    for entry in registry_entries():
        if not entry["visual"]:
            continue
        shown = entry.get("shown")
        if not isinstance(shown, list):
            wrong.append(f"{entry['id']}: no shown list")
            continue
        if len(set(shown)) != len(shown):
            wrong.append(f"{entry['id']}: a field appears twice in {shown}")
        rows = exported.get(entry["id"], [])
        missing = [
            field
            for field in shown
            if not rows or any(field not in row for row in rows)
        ]
        if missing:
            wrong.append(f"{entry['id']}: {missing} not in its export")
    assert not wrong, (
        "each entry that names a visual needs a shown list of the export fields "
        "its visual shows as recomputed values:\n" + "\n".join(wrong)
    )


def test_recount_scores_earth_1_000_and_venus_0_778():
    rows = load(RECOUNT_RESULTS)["results"]["sanity-solar-system"]
    assert rows == SOLAR_SYSTEM


def test_recount_funnel_drops_6449_and_keeps_21_of_6470():
    [funnel] = load(RECOUNT_RESULTS)["results"]["sanity-funnel"]
    assert funnel == FUNNEL
    assert sum(funnel[reason] for reason in DROPPED_REASONS) == funnel["dropped"]
    assert funnel["dropped"] + funnel["kept"] == funnel["all_planets"]


@pytest.mark.starter
def test_duckdb_agrees_with_pandas_on_the_headline_counts():
    assert duckdb_counts() == pandas_counts()


@pytest.mark.starter
def test_committed_recount_is_fresh():
    assert recount() == load(RECOUNT_RESULTS), (
        "checks/recount-results.json differs from a fresh recount of the starter CSVs; "
        "run `uv run python checks/recount.py` and commit the file."
    )
