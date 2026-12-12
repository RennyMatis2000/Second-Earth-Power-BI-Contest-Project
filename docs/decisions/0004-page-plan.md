# 0004. Three pages, with the planet file beside the solar system

- Status: Accepted (the recommendation)
- Area: Page plan · Reversibility: medium · Call: product
- Date: 2026-12-08

## Context

The brief allows 2 to 5 pages at 1920 x 1080, counting drillthrough pages and bookmark views that add analysis. A core interaction goal is that clicking a planet opens its file immediately. In Power BI a left-click on a visual can cross-filter visuals on the same page but cannot open another page; a drillthrough needs a button or a right-click.

## Options

| Option | Tradeoff |
|---|---|
| **3 pages, file beside hero** (chosen, recommended) | One click fills the file; a tight Shortlist grid and two pages spare under the limit. |
| 4 pages, file on own page | A roomier Shortlist and a full-page file, but two actions to open it. |
| 5 pages, add a title page | An opening page with the answer; uses the last page slot for little scoring value. |

## Decision

3 pages, file beside hero. One-click opening is the highest-priority interaction, and a third page of margin protects Fair Play.

Prototype to settle it: not needed

## Consequences

- Pages, in order: The Census, The Shortlist, How we decided. The starter's read-me pages are hidden, and no bookmark view adds analysis.
- Shortlist grid (1920 x 1080, 20 px gaps, set in architecture.md): headline band 120 px tall, content from y160; solar system 720 px wide; ranked table 680 px wide with six columns (planet with its rank, verdict, Earth similarity, in-zone chance, light years, transit) and all 21 rows visible; planet-file panel 440 px wide, which also shows the chance of a rocky size; a what-we-don't-know strip 160 px tall along the bottom.
- Clicking a planet in the solar system or a row in the ranked table cross-filters the planet-file panel; with nothing selected the panel shows the first-ranked planet or a hint to pick one.
- Per-planet error-bar charts live in the planet-file panel; the all-candidate certainty charts and the definition comparison live on How we decided.
- The count funnel from 6,470 to 21 sits on the Census, where it ends the public story and hands over to the Shortlist.
- Visuals carry each page's story and text names it: visual effectiveness means using charts to communicate the insight rather than relying on prose. Each page gets one story sentence, written before building and shown as the measure-driven headline; every other text element is a label, a legend, a caveat or alt text.
- Text-hidden check: with the headline and text boxes hidden, a reader can still tell from the hero which planets to observe first (Shortlist) and that discovery methods find what is easiest to find (Census).
- The planet-file panel is mostly visual: each key measurement drawn beside Earth's against the limits with its range; text only for star, distance, tier, transit and the measurement needed.
- Consistent design language: the headline band, legend and selection hint sit in the same place on every page.
- The Shortlist is the report's ending, its headline naming the first target; How we decided is the appendix a Board member can open.
- Before the design freezes, a cut-10% pass removes the element that adds least analytical value.
- Superseded by 0009 on 9 Dec 2026: three pages on 0009's grid, the third named The Evidence, the starter pages deleted and two hidden tooltip pages added.
