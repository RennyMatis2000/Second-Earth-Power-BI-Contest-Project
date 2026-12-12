import json

from recount import DEFAULT_STEP, FILE_STATE_FIELDS, RECOUNT_RESULTS
from write_results import DAX_RESULTS, MODEL_DEFINITION

UNKNOWN_TRANSIT = "Unknown: no transit seen, size estimated from mass"
EVIDENCE_PREFIX = "Evidence needed: "
OLD_SETTLING_LABELS = ("To settle:", "Next:", "Next measurement:")
DOT = "<circle cx='"
MUTED_RING = "fill='none' stroke='%235C5C5C' stroke-width='2'"


def exported(query_id: str) -> list[dict]:
    return json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"][query_id]


def card_of(title: str) -> dict:
    return next(row for row in exported("file-all") if row["title"] == title)


def certainty_rows() -> dict[tuple, dict]:
    return {
        (row["FlaggedName"], row["Transits"]): row
        for row in exported("shortlist-table")
        if row["Step"] == DEFAULT_STEP
    }


def test_gj_3378_b_has_an_estimated_size_with_no_range_and_no_seen_transit():
    gj = card_of("GJ 3378 b")
    assert gj["size"] == "estimated"
    assert gj["chance_rocky"] == "range unknown"
    assert gj["transits"] == "unknown"
    assert gj["testable"] == UNKNOWN_TRANSIT
    assert DOT in gj["size_bar"]
    assert "rx='2'" not in gj["size_bar"]


def test_kepler_62_f_has_no_zone_chance_and_a_muted_ring_for_its_starlight():
    kepler = card_of("Kepler-62 f")
    assert kepler["chance_zone"] == "error given as 0"
    assert "100%" not in kepler["chance_zone"]
    assert kepler["reason"] == "Starlight error given as 0"
    assert "error given as 0" in kepler["alt_zone"]
    assert DOT in kepler["zone_bar"]
    assert MUTED_RING in kepler["zone_bar"]
    assert "rx='2'" not in kepler["zone_bar"]


def test_every_card_reads_as_its_certainty_check_row():
    table = certainty_rows()
    cards = {(row["hovered"], row["transits"]): row for row in exported("file-all")}
    assert len(cards) == 21
    assert cards.keys() == table.keys()
    for key, card in cards.items():
        row = table[key]
        assert card["count"] == 1, key
        assert (card["chance_zone"], card["verdict"], card["size"]) == (
            row["in_zone"],
            row["verdict"],
            row["size"],
        ), key


def test_each_hovered_row_shows_its_own_card():
    states = {row["state"]: row for row in exported("file-states")}
    assert {state: (row["count"], row["title"]) for state, row in states.items()} == {
        "card TOI-700 d": (1, "TOI-700 d"),
        "card Kepler-1649 c": (1, "Kepler-1649 c"),
        "card TRAPPIST-1 e": (1, "TRAPPIST-1 e"),
        "card Kepler-1652 b": (1, "Kepler-1652 b"),
    }
    for row in states.values():
        whole = card_of(row["title"])
        assert {field: row[field] for field in FILE_STATE_FIELDS} == {
            field: whole[field] for field in FILE_STATE_FIELDS
        }, row["state"]


def card_evidence_problems(rows: list[dict]) -> list[str]:
    """Every Planet card settling line and testable alt text use Evidence needed and no
    retired label."""
    problems = []
    marker = f". {EVIDENCE_PREFIX}"
    for row in rows:
        name = row.get("title") or row.get("state")
        for field in ("settling", "alt_testable"):
            if field not in row:
                continue
            text = row[field] or ""
            if marker not in text:
                problems.append(f"{name} {field} does not contain {marker!r}: {text!r}")
            for retired in OLD_SETTLING_LABELS:
                if retired in text:
                    problems.append(
                        f"{name} {field} still holds retired label {retired!r}: {text!r}"
                    )
    return problems


def test_planet_card_model_and_recount_use_evidence_needed_label():
    measures_tmdl = (MODEL_DEFINITION / "tables" / "_Measures.tmdl").read_text(
        encoding="utf-8"
    )
    for measure in ("File Settling", "Alt File Testable"):
        block = measures_tmdl.split(f"measure '{measure}' =")[1].split(
            "displayFolder:"
        )[0]
        assert f'". {EVIDENCE_PREFIX}"' in block
        for retired in OLD_SETTLING_LABELS:
            assert retired not in block
    recounted = json.loads(RECOUNT_RESULTS.read_text(encoding="utf-8"))["results"]
    assert len(recounted["file-all"]) == 21
    assert card_evidence_problems(recounted["file-all"]) == []
    assert card_evidence_problems(recounted["file-states"]) == []
    planted = [
        {
            "title": "TOI-700 d",
            "settling": "● Re-measure first. Next: starlight",
            "alt_testable": "Verdict: Re-measure first. Next measurement: starlight.",
        }
    ]
    problems = card_evidence_problems(planted)
    assert len(problems) == 4


def test_exported_planet_card_uses_evidence_needed_label():
    problems = card_evidence_problems(exported("file-all")) + card_evidence_problems(
        exported("file-states")
    )
    assert not problems, "\n".join(problems)
