# 0009. Redesign the report as three plain pages on a light ground, with a three-step rank switch on the Shortlist

- Status: Accepted (the recommendation)
- Area: Page plan and look and feel · Reversibility: medium · Call: product
- Date: 2026-12-09

## Context

By 9 Dec the first build was complete and every number matched the recount, but its rendered pages carried 1,183 words and 38 visuals (the Shortlist alone 520 words and 17 visuals) on a dark ground, with the starter's four pages still in the file. The brief asks for careful analysis rather than starfields and for a complex universe made easy to understand; strong editorial reports use a light ground, a headline that states the finding with one accent, six or seven elements per page, a colour-blind palette button and a closing ask. Reviewing mockups drawn with the real numbers on 9 Dec 2026 confirmed this simpler direction. The analysis is unchanged: 0002's 21 candidates, 0005's tiers and 0008's ranges with their chances stand.

## Options

| Option | Tradeoff |
|---|---|
| **Three plain pages on a light ground** (chosen, recommended) | About 435 words over three pages, all built-in visuals, one ranked table with range bars and a three-step rank switch; the 3D hero and the planet-file panel go, and their details move to a hover card. Substantial rebuild effort two days before the deadline. |
| Keep the built report and trim it | The least rework; the dark hero, the crowded Shortlist and the starter pages stay. |
| Restyle the same layout in light | A light theme and fewer words on the current grid; the hero, the planet file and the strip still crowd the Shortlist. |

## Decision

Three plain pages on a light ground. The Shortlist answers the brief's question in one table that the switch reorders, the evidence gets its own page, and detail moves to hover cards, so each page reads at a glance.

Prototype to settle it: not needed

## Consequences

- Supersedes 0003 (the solar-system hero), 0004 (the page plan) and 0006 (the dark theme) where they differ; 0002, 0005 and 0008 stand. architecture.md holds each page's grid and the theme tokens.
- Three reachable pages, The Census, The Shortlist and The Evidence (was How we decided), and two hidden tooltip pages, Planet card and Method notes; no bookmarks. The starter's four pages are deleted, not hidden.
- Every page: a light ground; seven elements or fewer, slicers and the navigator included; 20 px padding, gaps and margins at 1920 x 1080; a headline that states the finding with its key name or number in the accent, one story sentence and about 120 words at most; the data line "Data: NASA Exoplanet Archive, extract of 15 Nov 2026."; the page navigator and a colour-blind palette switch in the same place.
- No first person and no meta text on any page; "Our tiers" becomes "Action tiers". No statistics terms on pages; odds read as a word with the number, such as "very likely, 92%", and ">99%" wherever a chance rounds to 100%.
- Every visual has an alt-text measure under 250 characters that states its finding and a tab-order position in reading order; decorative layers sit out of tab order in checks/decorative.json. Hotter sits on the left of every chart.
- All visuals are built-in; Deneb, the hero's tables and measures and the .pbiviz leave the report once nothing uses them.
- Light tokens in theme/roles.json: canvas #F3F0E8, text #18203A, muted #4A5568, accent #0A6B5C, warning #B26A00 (marks only), a grey context dot, zone fill #DDEFEA and the Census band #0B1020. The roles check computes every pair (text 4.5:1, marks 3:1); the base palette passes a colour-vision simulation, and the switch is an extra.
- The Shortlist ranks all 21 in one built-in table with range bars, reordered by a three-step switch (One score alone, Measured sizes only, Certainty check, the default), each step with its own headline and story line, and ends with the ask: observe Kepler-1649 c first.
- Documentation, README and write-up are updated alongside the rebuild so references to the retired hero, planet-file panel, strip and How we decided page are replaced cleanly.
- Implemented in five sequential milestones: foundation and decision records, The Shortlist, The Census, The Evidence, and final verification and delivery.
- Superseded by 0010 on 10 Dec 2026: the page plan, the light theme and the colour-blind switch give way to four image-led pages on white (The Census, The Shortlist, Three tests, Crossing); the analysis it carried stands.
