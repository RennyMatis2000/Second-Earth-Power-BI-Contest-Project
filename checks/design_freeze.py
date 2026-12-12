"""Write or check checks/design_freeze.json, the frozen layout of every page and visual.

Usage: uv run python checks/design_freeze.py [--write]

The snapshot holds, for every page in pages.json in its order, the page's name, display name,
visibility, width and height, and for every visual on it the folder name, visualType, whether
it is hidden, and its x, y, z, width and height. Tab order, alt text and text content stay out:
they change without changing the design. checks/test_design_freeze.py fails while the PBIR
differs from the snapshot. Without --write the script prints that difference; with --write it
rewrites the snapshot from the PBIR, for a deliberate fix committed together with it.
"""

import argparse
import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "report" / "SecondEarth.Report" / "definition" / "pages"
SNAPSHOT = ROOT / "checks" / "design_freeze.json"
POSITION = ("x", "y", "z", "width", "height")
VISIBLE = "AlwaysVisible"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def visual_entry(path: Path) -> dict:
    container = load(path)
    return {
        "name": path.parent.name,
        "visualType": container.get("visual", {}).get("visualType"),
        "isHidden": container.get("isHidden", False),
        **{key: container["position"][key] for key in POSITION},
    }


def snapshot(pages: Path = PAGES) -> dict:
    found = []
    for name in load(pages / "pages.json")["pageOrder"]:
        page = load(pages / name / "page.json")
        found.append(
            {
                "name": page["name"],
                "displayName": page["displayName"],
                "visibility": page.get("visibility", VISIBLE),
                "width": page["width"],
                "height": page["height"],
                "visuals": [
                    visual_entry(path)
                    for path in sorted((pages / name).glob("visuals/*/visual.json"))
                ],
            }
        )
    return {"pages": found}


def dump(frozen: dict) -> str:
    return json.dumps(frozen, indent=2, ensure_ascii=False) + "\n"


def difference(frozen: dict, current: dict) -> str:
    return "".join(
        difflib.unified_diff(
            dump(frozen).splitlines(keepends=True),
            dump(current).splitlines(keepends=True),
            SNAPSHOT.relative_to(ROOT).as_posix(),
            "the PBIR now",
            n=len(POSITION) + 3,
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--write", action="store_true", help="rewrite the snapshot from the PBIR"
    )
    current = snapshot()
    if parser.parse_args().write:
        SNAPSHOT.write_text(dump(current), encoding="utf-8", newline="\n")
        print(f"wrote {SNAPSHOT.relative_to(ROOT).as_posix()}")
        return 0
    found = difference(load(SNAPSHOT), current)
    print(found or "the PBIR matches the design freeze")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
