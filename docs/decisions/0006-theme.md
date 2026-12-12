# 0006. A dark theme on every page with one accent and one warning colour

- Status: Accepted (the recommendation)
- Area: Look and feel · Reversibility: medium · Call: product
- Date: 2026-12-08

## Context

The solar-system hero reads best on a dark stage for immediate visual impact. Dark themes often fail contrast, and mixing a dark panel into light pages doubles the colour sets to check. Accessibility is 10 of 50 points.

## Options

| Option | Tradeoff |
|---|---|
| **Dark throughout** (chosen, recommended) | The best stage for the 3D look and one colour set; dark contrast needs every pair checked. |
| Light editorial throughout | Stands apart from starfield entries and passes contrast easily; the solar system reads as a diagram. |
| Light with one dark panel | A dark hero on light pages; two colour sets to keep at contrast and two styles on one page. |

## Decision

Dark throughout. The solar-system hero is the centerpiece, and one polarity keeps contrast work to one checked set.

Prototype to settle it: not needed

## Consequences

- Theme tokens by role (canvas, surface, text, muted text, accent, warning, disputed grey, zone band) live in one Power BI theme JSON; architecture.md names them.
- One accent marks the Observe-now tier and the selected planet; grey carries context; amber marks only a range that crosses a limit. Colours are colour-blind safe and never the only cue: every tier is also a word and a shape.
- A script checks every text pair at 4.5:1 or more and every chart mark at 3:1 or more against the surface it sits on.
- Words in Segoe UI, numbers in Consolas; text 12 pt or more.
- A faint generic star image sits only behind the solar system, never behind text; no pictures of exoplanets.
- Superseded by 0009 on 9 Dec 2026: a light ground with the tokens in architecture.md; the one-accent, one-warning and contrast rules stand, and the star image goes.
