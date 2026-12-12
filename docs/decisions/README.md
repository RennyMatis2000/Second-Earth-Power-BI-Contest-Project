# Find Us a Second Earth: Architecture and Design Decisions

## Project goal

Find Us a Second Earth is a three-page Power BI report (plus one hidden tooltip page, Planet card) built on the organisers' NASA Exoplanet Archive starter semantic model (6,470 confirmed planets around 4,862 stars, extract frozen on 15 Nov 2026) for the Power BI Dataviz World Champs 2027 Round 2 brief.

Because a flagship space telescope can study only a few dozen worlds in detail, a selection board must decide which targets to observe first from a catalogue where key measurements are often estimated, uncertain or missing. The report answers that brief across three 1920 x 1080 pages built exclusively from built-in Power BI visuals in a restrained green, black and white palette:

- **The Census**: maps all 5,790 placed planets around their own stars, shows discoveries per year and discovery-method bias, and highlights the 21 rocky-sized habitable-zone worlds (0.32% of 6,470).
- **The Shortlist**: ranks all 21 candidates across four ordered action tiers (`Observe now` 5, `Re-measure first` 6, `Measure size first` 7, `Hold` 3) with Kepler-1649 c first, pairing a zero-scroll ranked table with a similarity-against-distance scatter, data-gap counts, a selected-candidate dossier card and a closing recommendation bar.
- **The method**: shows how three tests narrow 6,470 planets to 21, checks whether the top picks hold up across five alternative rankings in a sensitivity matrix, and plots starlight uncertainty ranges across the habitable zone.

Every number displayed in the report is checked against an independent Python recount of the starter CSVs.

## Core specifications

- [architecture.md](architecture.md): system overview, starter vs. added DAX model design, page structure, theme roles and verification flow.
- [guardrails.md](guardrails.md): the nine automated quality rules and the checks that enforce them.

## Architecture Decision Records

| # | Area | Decision | Status |
|---|---|---|---|
| [0001](0001-build-format.md) | Project format and toolchain | Build the report as a PBIP project with Power BI Desktop checks | Accepted |
| [0002](0002-definition.md) | Earth-like definition and shortlist size | Rank the organisers' 21 baseline planets and let verdicts carry certainty | Accepted |
| [0003](0003-solar-system.md) | Shortlist hero visual | Place the 21 candidates around our Sun by their depth in the habitable zone, and race a native and a Deneb build | Superseded by 0009 and 0010 |
| [0004](0004-page-plan.md) | Page plan | Three pages, with the planet file beside the solar system | Superseded by 0009 and 0010 |
| [0005](0005-verdicts.md) | Verdict rules and ranking | Judge candidates in four ordered action tiers, then rank by Earth Similarity within each | Accepted |
| [0006](0006-theme.md) | Look and feel | A dark theme on every page with one accent and one warning colour | Superseded by 0009 and 0010 |
| [0007](0007-guardrails.md) | Guardrails | Automated guardrails and verification checks from day one | Accepted |
| [0008](0008-uncertainty.md) | How uncertainty is shown | Show each range against its limits, with the chance it lies inside | Accepted |
| [0009](0009-redesign.md) | Page plan and look and feel | Redesign the report as three plain pages on a light ground, with a three-step rank switch on the Shortlist | Superseded by 0010 |
| [0010](0010-orbits-redesign.md) | Page plan and look and feel | Rebuild the report as three image-led pages on white, with Orbits as The Census (iterated to the final three-page design: The Census, The Shortlist and The method) | Accepted |

## Related documentation

- [writeup.md](../writeup.md): analytical answer, Earth-like definition, uncertainty and missing-data rules, design rationale and verification summary.
- [data-audit.md](../data-audit.md): catalogue grain, row counts, certainty counts, Solar System reference rows and Earth Similarity parity check generated from the starter CSVs.
- [accessibility.md](../accessibility.md): alt text, tab order, WCAG 2 contrast ratios, colour-vision simulation, keyboard traversal, inter-page routes and hover cards.
