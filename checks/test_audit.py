import difflib

import pytest
from audit import AUDIT_DOC, audit, render


@pytest.mark.starter
def test_committed_audit_doc_matches_a_fresh_run():
    fresh = render(audit()).splitlines()
    committed = AUDIT_DOC.read_text(encoding="utf-8").splitlines()
    diff = list(
        difflib.unified_diff(
            committed, fresh, "docs/data-audit.md", "fresh audit", n=0, lineterm=""
        )
    )
    assert not diff, (
        "docs/data-audit.md differs from a fresh audit; run "
        "`uv run python checks/audit.py` and commit the doc:\n" + "\n".join(diff[:40])
    )


@pytest.mark.starter
def test_earth_similarity_parity_has_no_mismatches():
    mismatches = audit().esi_mismatches
    assert not any(mismatches.values()), mismatches
