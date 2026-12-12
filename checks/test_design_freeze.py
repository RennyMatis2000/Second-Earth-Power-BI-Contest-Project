from design_freeze import SNAPSHOT, difference, load, snapshot


def test_the_pbir_matches_the_design_freeze():
    found = difference(load(SNAPSHOT), snapshot())
    assert not found, (
        "the pages or visuals differ from checks/design_freeze.json, and the design "
        "changes only for bugs. For a deliberate fix, run "
        "`uv run python checks/design_freeze.py --write` and commit the snapshot "
        "with the fix.\n" + found
    )
