# 0007. Automated guardrails and verification checks from day one

- Status: Accepted (the recommendation)
- Area: Guardrails · Reversibility: medium · Call: technical
- Date: 2026-12-08
- Rules and enforcers: [guardrails.md](guardrails.md)

## Context

Building pages and DAX measures rapidly makes it easy for regressions in Fair Play limits, accessibility, numerical accuracy, or starter-model integrity to slip through manual review. Putting those requirements into automated checks ensures regressions fail fast in tests rather than living only in prose. Because Power BI Desktop cannot run in CI, rendered checks and DAX exports run locally while CI validates the text files, theme contrast, and committed exports.

## Options

| Option | Tradeoff |
|---|---|
| **Full automated check suite from day one** (chosen, recommended) | Higher upfront setup cost, but every subsequent change is checked automatically for recount accuracy, PBIR lint, contrast, starter immutability, no-comments, secrets and CI hardening. |
| Lean four checks | Faster initial setup, but contrast, report structure and CI hardening fall back to manual review. |
| Manual review only | Fastest start, but rules drift quickly as pages and measures iterate. |

## Decision

Set up the full automated check suite from day one before building report pages. The checks directly protect the highest-risk quality criteria (Fair Play 5, Accessibility 10, Analytical Quality 10) and catch regressions immediately on every change.

Prototype to settle it: not needed

## Consequences

- The initial foundation wires up the checks in `guardrails.md`: the pandas recount harness (`checks/recount.py` and `checks/test_recount.py`), PBIR report linting (`checks/test_report_lint.py`), WCAG contrast checks (`checks/test_contrast.py`), starter-model immutability checks (`checks/test_starter_unchanged.py`), Python/DAX no-comments checks (`checks/test_no_comments.py`), secret scanning, PBIR Inspector (Fab Inspector) rules and the CI workflow before any report pages are built.
- Automated checks catch accidental regressions early rather than relying on manual inspection after the fact.
- Rendered checks (1920 x 1080 page screenshots and DAX query exports against the local model) run locally with Power BI Desktop because Desktop cannot run in CI; CI reruns the comparison against the committed DAX and recount exports and fails if the model hash is stale.
- See `guardrails.md` for each rule and its enforcer.
