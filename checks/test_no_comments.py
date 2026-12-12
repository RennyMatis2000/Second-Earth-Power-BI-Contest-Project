import io
import re
import subprocess
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLES = ROOT / "report" / "SecondEarth.SemanticModel" / "definition" / "tables"
SKIP_DIRS = {"data", "dist", "report", "templates"}
ALLOWED_PYTHON = re.compile(
    r"#\s*(noqa\b|type:|fmt:|pragma\b|ruff:|SPDX-License-Identifier:|Copyright\b|gotcha:|https?://\S+/issues/\d+)"
)
DAX_MEMBER = re.compile(r"^\t(measure|column)\s+('(?:[^']|'')*'|[^\s=]+)\s*=\s*(.*)$")
CALCULATED_PARTITION = re.compile(r"^\tpartition\s+.*=\s*calculated\s*$")
DAX_LITERALS = re.compile(r"\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*'|\[[^\]]*\]")
DAX_COMMENT = re.compile(r"//|--|/\*")


def python_files():
    for path in sorted(ROOT.rglob("*.py")):
        parts = path.relative_to(ROOT).parts
        if parts[0] in SKIP_DIRS or any(part.startswith(".") for part in parts):
            continue
        yield path


def disallowed_python_comments(path: Path) -> list[str]:
    found = []
    tokens = tokenize.generate_tokens(
        io.StringIO(path.read_text(encoding="utf-8")).readline
    )
    for token in tokens:
        if token.type != tokenize.COMMENT:
            continue
        line = token.start[0]
        if line == 1 and token.string.startswith("#!"):
            continue
        if not ALLOWED_PYTHON.match(token.string):
            found.append(f"{path.relative_to(ROOT)}:{line}: {token.string}")
    return found


def depth(line: str) -> int:
    return len(line) - len(line.lstrip("\t"))


def continuation(
    lines: list[str], start: int, deeper_than: int
) -> list[tuple[int, str]]:
    taken = []
    fenced = lines[start - 1].rstrip().endswith("```")
    for index in range(start, len(lines)):
        line = lines[index]
        if fenced:
            if line.strip() == "```":
                break
            taken.append((index, line))
        elif not line.strip() or depth(line) > deeper_than:
            taken.append((index, line))
        else:
            break
    return taken


def dax_expressions(path: Path) -> list[tuple[int, str]]:
    lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    found = []
    for index, line in enumerate(lines):
        member = DAX_MEMBER.match(line)
        if member:
            rest = member.group(3).strip()
            if rest and rest != "```":
                found.append((index, rest))
            else:
                found.extend(continuation(lines, index + 1, 2))
        elif CALCULATED_PARTITION.match(line):
            for source_index in range(index + 1, len(lines)):
                source = lines[source_index]
                if source.strip() and depth(source) <= 1:
                    break
                if source.strip().startswith("source ="):
                    rest = source.strip()[len("source =") :].strip()
                    if rest and rest != "```":
                        found.append((source_index, rest))
                    else:
                        found.extend(continuation(lines, source_index + 1, 2))
                    break
    return found


def test_python_has_only_allowed_comments():
    found = [
        comment
        for path in python_files()
        for comment in disallowed_python_comments(path)
    ]
    assert not found, (
        "Comments are not allowed in Python here (see guardrails.md):\n"
        + "\n".join(found)
    )


def test_ruff_finds_no_commented_out_code():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--select",
            "ERA001",
            "--output-format",
            "concise",
            str(ROOT),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_dax_has_no_comments():
    found = []
    for path in sorted(TABLES.glob("*.tmdl")):
        for index, text in dax_expressions(path):
            if DAX_COMMENT.search(DAX_LITERALS.sub(" ", text)):
                found.append(f"{path.name}:{index + 1}: {text.strip()}")
    assert not found, (
        "DAX comments are not allowed; use the measure's /// description:\n"
        + "\n".join(found)
    )


def test_every_measure_has_a_description():
    found = []
    for path in sorted(TABLES.glob("*.tmdl")):
        lines = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
        for index, line in enumerate(lines):
            if line.startswith("\tmeasure ") and not (
                index and lines[index - 1].strip().startswith("///")
            ):
                found.append(f"{path.name}:{index + 1}: {line.strip()}")
    assert not found, (
        "Every measure needs a /// description line above it:\n" + "\n".join(found)
    )
