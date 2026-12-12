import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ROLES = ROOT / "theme" / "roles.json"
THEME = json.loads(ROLES.read_text(encoding="utf-8"))
BAND = "band:"
BAND_COLOURS = {
    "ring": "#2E7D4B",
    "protractor": "#FFFFFE",
    "ink_circle": "#3B3A38",
}


def colour(name: str, theme: dict = THEME) -> str:
    if name.startswith(BAND):
        image = name.removeprefix(BAND)
        assert image in theme["bands"], f"{name}: roles.json names no band {image!r}"
        return BAND_COLOURS[image].upper()
    return theme["roles"][name].upper()


def luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float:
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def pair_problem(pair: dict, theme: dict = THEME) -> str | None:
    ratio = contrast(colour(pair["fg"], theme), colour(pair["bg"], theme))
    needed = theme["minimum"][pair["kind"]]
    if ratio >= needed:
        return None
    return f"{pair['fg']} on {pair['bg']} is {ratio:.2f}:1, {pair['kind']} needs {needed}:1"


def grounds(theme: dict = THEME) -> list[str]:
    """White, paper, ink (the Census's dark orbit disc) and each image's band colour: every
    ground a role could be drawn on."""
    return ["canvas", "paper", "ink", *(f"{BAND}{image}" for image in theme["bands"])]


def coverage_problems(theme: dict = THEME) -> list[str]:
    """Every role on every ground is a drawn pair, checked against its minimum, or exempt with
    the reason it needs no ratio; never both, never neither. Every band is in a pair."""
    drawn = {(pair["fg"], pair["bg"]) for pair in theme["pairs"]}
    exempt = {
        (entry["fg"], entry["bg"]): entry.get("reason", "")
        for entry in theme.get("exempt", [])
    }
    problems = []
    for fg in theme["roles"]:
        for bg in grounds(theme):
            if fg == bg:
                continue
            ratio = contrast(colour(fg, theme), colour(bg, theme))
            listed = ((fg, bg) in drawn, (fg, bg) in exempt)
            if listed == (False, False):
                problems.append(
                    f"{fg} on {bg} is {ratio:.2f}:1, in no pair and not exempt"
                )
            elif listed == (True, True):
                problems.append(f"{fg} on {bg} is both a drawn pair and exempt")
    problems += [
        f"{fg} on {bg} is exempt with no reason"
        for (fg, bg), reason in exempt.items()
        if not reason.strip()
    ]
    in_a_pair = {name for pair in theme["pairs"] for name in (pair["fg"], pair["bg"])}
    problems += [
        f"{band} is in no pair" for band in grounds(theme)[1:] if band not in in_a_pair
    ]
    return problems


@pytest.mark.parametrize(
    "pair",
    THEME["pairs"],
    ids=lambda pair: f"{pair['kind']}:{pair['fg']}-on-{pair['bg']}",
)
def test_role_pair_meets_wcag(pair):
    problem = pair_problem(pair)
    assert problem is None, problem


def test_every_role_on_every_ground_is_a_checked_pair_or_exempt():
    problems = coverage_problems()
    assert not problems, "\n".join(problems)


def test_contrast_rule_fails_a_faint_pair_on_a_band():
    faint = {"kind": "text", "fg": "context dot", "bg": "band:protractor"}
    assert pair_problem(faint) == (
        "context dot on band:protractor is 3.03:1, text needs 4.5:1"
    )
    grey_on_ring = {"kind": "mark", "fg": "grey", "bg": "band:ring"}
    assert pair_problem(grey_on_ring) == "grey on band:ring is 1.32:1, mark needs 3.0:1"
    grey_on_ink = {"kind": "mark", "fg": "grey", "bg": "ink"}
    assert pair_problem(grey_on_ink) == "grey on ink is 2.82:1, mark needs 3.0:1"
    dot_on_paper = {"kind": "mark", "fg": "context dot", "bg": "paper"}
    assert pair_problem(dot_on_paper) == "context dot on paper is 2.78:1, mark needs 3.0:1"


def test_coverage_rule_fails_an_unlisted_role_a_dropped_pair_and_a_bare_exemption():
    teal = THEME | {"roles": THEME["roles"] | {"teal": "#0A6B5C"}}
    assert coverage_problems(teal) == [
        f"teal on {ground} is {contrast('#0A6B5C', colour(ground)):.2f}:1, "
        "in no pair and not exempt"
        for ground in grounds()
    ]
    ink_on_ring = {"kind": "mark", "fg": "ink", "bg": "band:ring"}
    dropped = THEME | {"pairs": [p for p in THEME["pairs"] if p != ink_on_ring]}
    assert coverage_problems(dropped) == [
        "ink on band:ring is 3.73:1, in no pair and not exempt"
    ]
    both = THEME | {
        "exempt": [*THEME["exempt"], {"fg": "ink", "bg": "band:ring", "reason": "x"}]
    }
    assert coverage_problems(both) == [
        "ink on band:ring is both a drawn pair and exempt"
    ]
    bare = THEME | {
        "exempt": [
            entry | {"reason": ""}
            if entry["fg"] == "charcoal" and entry["bg"] == "band:ring"
            else entry
            for entry in THEME["exempt"]
        ]
    }
    assert coverage_problems(bare) == ["charcoal on band:ring is exempt with no reason"]
    unpaired_band = THEME | {
        "pairs": [p for p in THEME["pairs"] if "band:ink_circle" not in p.values()]
    }
    assert coverage_problems(unpaired_band) == ["band:ink_circle is in no pair"]


def test_the_roles_hold_one_palette():
    assert "palettes" not in THEME, "0010 drops the colour-blind switch"
