"""The starter's tables, columns, relationships and Power Query never change.

Run `uv run python checks/test_starter_unchanged.py` only to write the baseline at the first PBIP save.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFINITION = ROOT / "report" / "SecondEarth.SemanticModel" / "definition"
BASELINE = ROOT / "checks" / "baseline" / "starter-tmdl.json"
STARTER_TABLES = ("DimDiscovery", "DimStar", "DimYear", "FactPlanet", "RefSolarSystem")
MEMBER = re.compile(
    r"^(\t*)(column|partition|expression|measure|hierarchy|table|relationship)\s+('(?:[^']|'')*'|[^\s=]+)"
)
PARTITION_SOURCE = re.compile(r"^\tpartition\s+(?:'(?:[^']|'')*'|[^\s=]+)\s*=\s*(\S+)")


def depth(line: str) -> int:
    return len(line) - len(line.lstrip("\t"))


def members(path: Path, level: int) -> dict[str, dict[str, list[str]]]:
    lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    found: dict[str, dict[str, list[str]]] = {}
    block: list[str] | None = None
    for line in lines:
        match = MEMBER.match(line)
        if match and len(match.group(1)) == level:
            block = [line.rstrip()]
            found.setdefault(match.group(2), {})[match.group(3)] = block
        elif block is not None and line.strip() and depth(line) <= level:
            block = None
        elif (
            block is not None
            and line.strip()
            and not line.strip().startswith("annotation ")
        ):
            block.append(line.rstrip())
    return found


def starter_snapshot() -> dict:
    tables = {}
    for table in STARTER_TABLES:
        parts = members(DEFINITION / "tables" / f"{table}.tmdl", 1)
        tables[table] = {
            "columns": parts.get("column", {}),
            "partitions": parts.get("partition", {}),
        }
    expressions = members(DEFINITION / "expressions.tmdl", 0).get("expression", {})
    relationships = members(DEFINITION / "relationships.tmdl", 0).get(
        "relationship", {}
    )
    return {
        "tables": tables,
        "expressions": expressions,
        "relationships": relationships,
    }


def test_starter_tables_columns_and_queries_unchanged():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    now = starter_snapshot()
    changes = []
    for table, expected in baseline["tables"].items():
        current = now["tables"][table]
        for name, lines in expected["columns"].items():
            if current["columns"].get(name) != lines:
                changes.append(f"{table} column {name} changed or removed")
        if current["partitions"] != expected["partitions"]:
            changes.append(f"{table} partition (Power Query) changed")
    if now["expressions"] != baseline["expressions"]:
        changes.append("expressions.tmdl (Power Query parameters) changed")
    for name, lines in baseline["relationships"].items():
        if now["relationships"].get(name) != lines:
            ends = " ".join(line.strip() for line in lines[1:])
            changes.append(f"relationship {name} ({ends}) changed or removed")
    assert not changes, (
        "Starter model changed; add new columns or measures instead:\n"
        + "\n".join(changes)
    )


def test_added_tables_are_calculated():
    found = []
    for path in sorted((DEFINITION / "tables").glob("*.tmdl")):
        if path.stem in STARTER_TABLES:
            continue
        lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        sources = [
            match.group(1)
            for match in map(PARTITION_SOURCE.match, lines)
            if match is not None
        ]
        if not sources or any(source != "calculated" for source in sources):
            found.append(f"{path.name}: partition sources {sources or 'none'}")
    assert not found, (
        "Tables added to the starter must be calculated tables "
        "(partition <name> = calculated), never Power Query:\n" + "\n".join(found)
    )


if __name__ == "__main__":
    BASELINE.parent.mkdir(exist_ok=True)
    BASELINE.write_text(
        json.dumps(starter_snapshot(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
