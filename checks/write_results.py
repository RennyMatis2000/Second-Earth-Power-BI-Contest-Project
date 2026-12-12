"""Write checks/dax-results.json from saved DAX query results, stamped with the model hash.

Usage: uv run python checks/write_results.py <folder>

<folder> holds <id>.json for every entry in checks/numbers/*.json: a JSON array with one
object per result row, keyed by column name, as checks/run_dax.ps1 writes it against an open
Power BI Desktop window for report/SecondEarth.pbip. Column names such as "FactPlanet[planets]"
or "[planets]" are stored as "planets"; two columns that would store under one name stop the
run.
"""

import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "checks"
REGISTRY = CHECKS / "numbers"
DAX_RESULTS = CHECKS / "dax-results.json"
MODEL_DEFINITION = ROOT / "report" / "SecondEarth.SemanticModel" / "definition"
HASH_SKIPS = ("cultures/",)


def model_hash(definition: Path = MODEL_DEFINITION) -> str:
    digest = hashlib.sha256()
    paths = sorted(
        (path.relative_to(definition).as_posix(), path)
        for path in definition.rglob("*.tmdl")
    )
    for relative, path in paths:
        if relative.startswith(HASH_SKIPS):
            continue
        text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        digest.update(relative.encode() + b"\0" + text.encode() + b"\0")
    return digest.hexdigest()


def column_name(raw: str) -> str:
    match = re.search(r"\[([^\]]*)\]$", raw)
    return match.group(1) if match else raw


def clashing_columns(row: dict) -> list[str]:
    names: dict[str, list[str]] = {}
    for key in row:
        names.setdefault(column_name(key), []).append(key)
    return [
        f"{' and '.join(keys)} would all store as {name!r}"
        for name, keys in names.items()
        if len(keys) > 1
    ]


def rows_from(path: Path) -> list[dict]:
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise SystemExit(f"{path} must hold a JSON array of row objects")
    clashes = sorted({clash for row in rows for clash in clashing_columns(row)})
    if clashes:
        raise SystemExit(
            f"query {path.stem}: {'; '.join(clashes)}; give them distinct names in the query"
        )
    return [{column_name(key): value for key, value in row.items()} for row in rows]


def registry_entries() -> list[dict]:
    """Every registered query: the entries of each page's file in checks/numbers/, in file-name order."""
    return [
        entry
        for path in sorted(REGISTRY.glob("*.json"))
        for entry in json.loads(path.read_text(encoding="utf-8"))["entries"]
    ]


def write(folder: Path) -> dict:
    entries = registry_entries()
    missing = [
        entry["id"]
        for entry in entries
        if not (folder / f"{entry['id']}.json").is_file()
    ]
    if missing:
        raise SystemExit(f"no query result in {folder} for: {', '.join(missing)}")
    payload = {
        "model_hash": model_hash(),
        "exported_on": date.today().isoformat(),
        "results": {
            entry["id"]: rows_from(folder / f"{entry['id']}.json") for entry in entries
        },
    }
    DAX_RESULTS.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    write(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
