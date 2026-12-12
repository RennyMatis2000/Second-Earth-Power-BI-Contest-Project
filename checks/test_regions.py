import copy
import re

from test_report_lint import (
    ROOT,
    box,
    label,
    load,
    page_visuals,
    registry_files,
    visible_pages,
)

MAX_REGIONS = 7
FOOTER = "footer"
ARCHITECTURE = ROOT / "docs" / "decisions" / "architecture.md"


def recorded_footer() -> tuple:
    """The footer box every page shares, as architecture.md's Regions section gives it."""
    text = ARCHITECTURE.read_text(encoding="utf-8")
    found = re.search(r"the uncounted footer \((\d+), (\d+), (\d+), (\d+)\)", text)
    assert found, "architecture.md gives no uncounted footer box"
    return tuple(int(value) for value in found.groups())


def regions() -> dict[str, list[dict]]:
    """Each page's named regions from checks/regions/<page>.json, keyed by page folder name."""
    return {
        held["page"]: held["regions"]
        for held in (load(path) for path in registry_files("regions"))
    }


def inside(inner: tuple, outer: tuple) -> bool:
    x, y, width, height = inner
    left, top, outer_width, outer_height = outer
    return (
        left <= x
        and top <= y
        and x + width <= left + outer_width
        and y + height <= top + outer_height
    )


def overlap(first: tuple, second: tuple) -> bool:
    x, y, width, height = first
    left, top, other_width, other_height = second
    return (
        x < left + other_width
        and left < x + width
        and y < top + other_height
        and top < y + height
    )


def region_problems(page: str, held: list[dict], placed: list[dict]) -> list[str]:
    """At most seven counted regions; only the footer goes uncounted, in the box architecture.md
    records; two regions overlap only when one holds the other, and no two share a box; every
    visual on the page sits inside a region, its innermost one."""
    problems = []
    uncounted = [region for region in held if not region.get("counted", True)]
    others = [region["name"] for region in uncounted if region["name"] != FOOTER]
    if others:
        problems.append(f"{page}: only the footer may go uncounted, not {others}")
    footer = recorded_footer()
    for region in uncounted:
        if region["name"] == FOOTER and tuple(region["box"]) != footer:
            problems.append(
                f"{page}: footer box {tuple(region['box'])} is not architecture.md's {footer}"
            )
    counted = [region["name"] for region in held if region.get("counted", True)]
    if len(counted) > MAX_REGIONS:
        problems.append(
            f"{page}: {len(counted)} regions, at most {MAX_REGIONS}: {counted}"
        )
    names = [region["name"] for region in held]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        problems.append(f"{page}: region names repeated: {repeated}")
    for index, first in enumerate(held):
        for second in held[index + 1 :]:
            a, b = tuple(first["box"]), tuple(second["box"])
            if a == b:
                problems.append(
                    f"{page}: regions {first['name']} and {second['name']} share the box {a}"
                )
            elif overlap(a, b) and not (inside(a, b) or inside(b, a)):
                problems.append(
                    f"{page}: regions {first['name']} {a} and {second['name']} {b} "
                    "overlap without one holding the other"
                )
    for visual in placed:
        if not any(inside(box(visual), tuple(region["box"])) for region in held):
            problems.append(
                f"{label(page, visual)} at {box(visual)} lies in no region of its page"
            )
    return problems


def innermost(visual: dict, held: list[dict]) -> str | None:
    holding = [region for region in held if inside(box(visual), tuple(region["box"]))]
    if not holding:
        return None
    smallest = min(holding, key=lambda region: region["box"][2] * region["box"][3])
    return smallest["name"]


def test_every_visible_page_has_one_regions_file():
    held = sorted(regions())
    assert held == sorted(page["name"] for _, page in visible_pages()), (
        "each visible page needs one checks/regions/<page>.json, and no other page one"
    )


def test_every_page_has_at_most_seven_regions_and_every_visual_sits_in_one():
    held = regions()
    problems = [
        problem
        for folder, page in visible_pages()
        for problem in region_problems(
            page["displayName"], held.get(page["name"], []), page_visuals(folder)
        )
    ]
    assert not problems, "\n".join(problems)


def test_every_page_counts_its_header_and_leaves_its_footer_uncounted():
    for page, held in regions().items():
        counted = {region["name"]: region.get("counted", True) for region in held}
        assert counted.get("header") is True, f"{page}: no counted header region"
        assert counted.get(FOOTER) is False, f"{page}: no uncounted footer region"


def test_region_rule_fails_uncounted_callouts_and_a_footer_over_the_page():
    held = copy.deepcopy(next(iter(regions().values())))
    placed = [planted_visual("title", (96, 16, 1724, 102))]
    assert region_problems("p", held, placed) == []
    callouts = held + [
        {"name": f"callout {n}", "box": [100 + 120 * n, 400, 100, 40], "counted": False}
        for n in range(8)
    ]
    assert region_problems("p", callouts, placed) == [
        "p: only the footer may go uncounted, not "
        + str([f"callout {n}" for n in range(8)])
    ]
    page_wide = copy.deepcopy(held)
    for region in page_wide:
        if region["name"] == FOOTER:
            region["box"] = [0, 0, 1920, 1080]
    stray = planted_visual("stray", (1840, 500, 60, 60))
    assert region_problems("p", page_wide, [*placed, stray]) == [
        "p: footer box (0, 0, 1920, 1080) is not architecture.md's (96, 1000, 1728, 64)"
    ]
    twins = held + [{"name": "twin", "box": list(held[0]["box"])}]
    assert region_problems("p", twins, placed) == [
        f"p: regions {held[0]['name']} and twin share the box {tuple(held[0]['box'])}"
    ]


def planted_visual(name: str, at: tuple) -> dict:
    x, y, width, height = at
    return {
        "name": name,
        "position": {"x": x, "y": y, "width": width, "height": height},
        "visual": {"visualType": "textbox"},
    }


def test_region_rule_fails_an_eighth_region_an_overlap_and_a_visual_outside():
    held = copy.deepcopy(next(iter(regions().values())))
    placed = [planted_visual("title", (96, 16, 1724, 102))]
    assert region_problems("p", held, placed) == []
    eight = held + [
        {"name": f"extra {n}", "box": [100 + 120 * n, 400, 100, 40]} for n in range(8)
    ]
    counted = [r["name"] for r in eight if r.get("counted", True)]
    assert f"p: {len(counted)} regions, at most 7: {counted}" in region_problems(
        "p", eight, placed
    )
    crossing = held + [{"name": "crossing", "box": [1700, 60, 300, 40]}]
    assert region_problems("p", crossing, placed) == [
        (
            "p: regions header (0, 0, 1920, 160) and crossing (1700, 60, 300, 40) "
            "overlap without one holding the other"
        )
    ]
    stray = planted_visual("stray", (1840, 500, 60, 60))
    assert region_problems("p", held, [*placed, stray]) == [
        "p/stray (textbox) at (1840, 500, 60, 60) lies in no region of its page"
    ]


def test_a_visual_in_a_nested_region_belongs_to_the_innermost():
    held = [
        {"name": "seats", "box": [96, 200, 1400, 800]},
        {"name": "hero", "box": [620, 720, 340, 170]},
    ]
    hero = planted_visual("hero card", (640, 740, 300, 120))
    assert region_problems("p", held, [hero]) == []
    assert innermost(hero, held) == "hero"
    assert innermost(planted_visual("seat", (200, 300, 50, 50)), held) == "seats"
