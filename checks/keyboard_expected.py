"""Write what the keyboard-only run expects to a JSON file, and check the run's record against it.

Usage: uv run python checks/keyboard_expected.py <file>
       uv run python checks/keyboard_expected.py --check <file> <focus-sequences.json>

checks/keyboard_run.ps1 runs it before Desktop starts and checks the run against the file:

- pages: each visible page in pages.json order, with its reading order as the tab-order lint
  derives it (reading_order in checks/test_report_lint.py, over every visual that
  checks/decorative/<page>.json does not list, hidden ones included), less the hidden visuals, which
  Desktop does not draw and so cannot focus; its hidden and decorative visuals; its page
  navigator; whether page.json draws its background from an image; and pane_presses_allowed,
  the presses of Ctrl+F6 the run may need after a page change onto it: one on a page with a
  background image, since Desktop then moves the focus to its Report view button, none on any
  other page.
- tables: every table a keyboard user walks, from the "tables" list of each page's
  checks/keyboard/<page>.json, in page order: its page, its visual, how many presses of
  ArrowRight take the focus from the cell Ctrl+Right lands on to the rank column, and for each
  rank its file lists, the table row that holds it (its place in the registry entry's committed
  export, counted from first_rank) with the text of its rank cell and the planet's name. The run
  opens on the first page and walks each page's tables after its Tab round.

With --check it reads the run's focus-sequences.json and prints, one per line, each page reached
with more presses of Ctrl+F6 after its page change than its pane_presses_allowed and each rank of
an expected table the run did not read in its row, and exits 1 if there is any; keyboard_run.ps1
runs it at the end of every run.
"""

import json
import sys
from pathlib import Path

from recount import registry_entries
from test_report_lint import (
    CHECKS,
    PAGES,
    alt_measure,
    decorative,
    load,
    page_visuals,
    reading_order,
    tab_order,
    visible_pages,
)
from write_results import DAX_RESULTS

KEYBOARD = CHECKS / "keyboard"
NAVIGATOR = "pageNavigator"
PANE_PRESSES_ON_AN_IMAGE_PAGE = 1


def keyboard_files() -> list[dict]:
    return [load(path) for path in sorted(KEYBOARD.glob("*.json"))]


def table_walk(files: list[dict], exported: dict) -> list[dict]:
    """Every table a keyboard user walks: its page, its visual, the presses of ArrowRight
    to its rank column and, for each rank its file lists, the table row that holds it, the
    rank cell's text and the planet's name from its export."""
    walks = []
    for held in files:
        for table in held.get("tables", []):
            entry = next(e for e in registry_entries() if e["id"] == table["entry"])
            page, visual = entry["visual"].split("/")
            rows = exported[table["entry"]]
            first = table.get("first_rank", 1)
            walks.append(
                {
                    "page": page,
                    "table": visual,
                    "rank_column": table.get("rank_column", 0),
                    "ranks": [
                        {
                            "rank": rank,
                            "row": rank - first + 1,
                            "rank_text": rows[rank - first][table["rank_text"]],
                            "planet": rows[rank - first][table["planet"]],
                        }
                        for rank in table["ranks"]
                    ],
                }
            )
    return walks


def by_hand_problems(files: list[dict]) -> list[str]:
    """Every keyboard file that still leaves a table to be walked by hand."""
    return [
        f"{held['page']}: a table is walked by hand ({held['by_hand']['entry']}); "
        "list it under tables so the run walks it"
        for held in files
        if held.get("by_hand")
    ]


def background_image(page: dict) -> bool:
    return any(
        "image" in background.get("properties", {})
        for background in page.get("objects", {}).get("background", [])
    )


def page_entry(folder: Path, page: dict, skip: set[tuple[str, str]]) -> dict:
    shown = [v for v in page_visuals(folder) if (page["name"], v["name"]) not in skip]
    image = background_image(page)
    return {
        "id": page["name"],
        "name": page["displayName"],
        "reading_order": [
            {
                "visual": v["name"],
                "tab_order": tab_order(v),
                "alt_measure": alt_measure(v),
            }
            for v in reading_order(shown)
            if not v.get("isHidden")
        ],
        "hidden": [v["name"] for v in shown if v.get("isHidden")],
        "decorative": sorted(name for page_id, name in skip if page_id == page["name"]),
        "navigator": next(
            v["name"] for v in shown if v["visual"]["visualType"] == NAVIGATOR
        ),
        "background_image": image,
        "pane_presses_allowed": PANE_PRESSES_ON_AN_IMAGE_PAGE if image else 0,
    }


def pane_press_problems(expected: dict, record: dict) -> list[str]:
    pages = {page["name"]: page for page in expected["pages"]}
    problems = []
    for reached in record["pages"]:
        page = pages[reached["page"]]
        presses = reached["pane_presses"]
        if presses <= page["pane_presses_allowed"]:
            continue
        rule = (
            "a page with a background image allows one"
            if page["background_image"]
            else "the page has no background image, so its page change must leave "
            "the focus on its canvas"
        )
        problems.append(
            f"{page['name']}: reached with {presses} "
            f"{'press' if presses == 1 else 'presses'} of Ctrl+F6 after the page "
            f"change; {rule}"
        )
    return problems


def walk_problems(expected: dict, record: dict) -> list[str]:
    """Every rank of every expected table that the run did not read in its row."""
    read_rows = {(row["table"], row["rank"]): row for row in record.get("rows", [])}
    problems = []
    for table in expected["tables"]:
        for rank in table["ranks"]:
            row = read_rows.get((table["table"], rank["rank"]))
            if row is None:
                problems.append(f"{table['table']}: rank {rank['rank']} was not walked")
            elif row["row_text"] != rank["rank_text"]:
                problems.append(
                    f"{table['table']}: row {rank['row']} reads {row['row_text']!r}, "
                    f"not rank {rank['rank_text']!r}"
                )
    return problems


def read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def expected() -> dict:
    skip = decorative()
    by_id = {page["name"]: (folder, page) for folder, page in visible_pages()}
    order = load(PAGES / "pages.json")["pageOrder"]
    pages = [page_entry(*by_id[name], skip) for name in order if name in by_id]
    exported = json.loads(DAX_RESULTS.read_text(encoding="utf-8"))["results"]
    files = keyboard_files()
    problems = by_hand_problems(files)
    if problems:
        raise SystemExit("; ".join(problems))
    return {"pages": pages, "tables": table_walk(files, exported)}


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        wanted, done = read(sys.argv[2]), read(sys.argv[3])
        problems = pane_press_problems(wanted, done) + walk_problems(wanted, done)
        for problem in problems:
            print(problem)
        sys.exit(1 if problems else 0)
    Path(sys.argv[1]).write_text(
        json.dumps(expected(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
