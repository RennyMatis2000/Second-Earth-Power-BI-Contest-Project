# 0001. Build the report as a PBIP project with Power BI Desktop checks

- Status: Accepted (the recommendation)
- Area: Project format and toolchain · Reversibility: hard · Call: technical
- Date: 2026-12-08

## Context

Every page and measure change needs a readable git diff, automated linting and testing, and a rendered visual check. A `.pbix` file is binary, Power BI Desktop does not reload project files from disk while open, and the judges open the submitted `.pbix` on their own machines.

## Options

| Option | Tradeoff |
|---|---|
| **PBIP + Power BI Desktop checks** (chosen, recommended) | Semantic model stored as TMDL text and report pages as PBIR JSON in git, checked with automated tests and rendered in Desktop after each change; readable diffs and reproducible builds, though malformed text files stop Desktop from opening. |
| Binary `.pbix` edited only in Desktop | Always produces a valid file, but binary snapshots cannot be diffed in git or checked automatically before export. |
| PBIP text edits without Desktop checks | Fast iteration in text files, but layout, rendering and DAX results stay unverified until Desktop loads the project. |

## Decision

PBIP with Power BI Desktop checks. Storing TMDL and PBIR text files in git enables readable diffs, automated linting and testing, and reproducible builds; Power BI Desktop remains the renderer used to refresh local calculations, check visuals and export the final `.pbix` as the judges will see it.

Prototype to settle it: save the starter as a PBIP project, export a `.pbix` via Save As and reopen it in Desktop, verify that TMDL model edits and PBIR page edits load cleanly, and confirm the automated checks run end to end.

## Consequences

- Power BI Desktop from the Microsoft Store (2.160.1233) is the Desktop build used for rendering and export, chosen on 8 Dec 2026 after the standalone installer did not install. It needs no sign-in for local PBIP work, and because it updates automatically, any render shift after an update is checked against Desktop's Help > About version.
- Desktop stays closed while PBIP files are edited on disk, and is reopened after changes to refresh, render and visually check the result.
- The starter's tables and columns are never changed. Everything new is a DAX measure, calculated column or calculated table; Power Query is not edited, so the submitted `.pbix` never refreshes from a local path.
- Pages and visuals are created by copying PBIR definitions that Desktop saved rather than writing visual schemas from scratch.
- The submission `.pbix` is produced by Save As from the PBIP project; starter CSV files stay git-ignored in `data/starter/`.
