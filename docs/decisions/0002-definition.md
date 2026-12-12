# 0002. Rank the organisers' 21 baseline planets and let verdicts carry certainty

- Status: Accepted (the recommendation)
- Area: Earth-like definition and shortlist size · Reversibility: hard · Call: product
- Date: 2026-12-08

## Context

The brief asks for a stated Earth-like definition and 5 to 25 ranked candidates. Almost every posted entry uses the organisers' baseline. Data profiling found 21 baseline planets, 18 without the 3 disputed ones, and 6 whose whole range is rocky and in zone by the organisers' certainty flags (3 without TRAPPIST-1).

## Options

| Option | Tradeoff |
|---|---|
| **Baseline 21** (chosen, recommended) | Matches the organisers' IsBaselineCandidate column; certainty is shown by verdicts and ranges rather than by shrinking the list. |
| Baseline minus disputed, 18 | A cleaner list, but the count no longer matches the organisers' column and the 3 dropped planets still need explaining. |
| Strict 6 + watch list | The most defensible ranking, but close to the minimum of 5, a sparse solar system, and the nearest planets go unranked. |

## Decision

Baseline 21. The definition is not where an entry stands out, the count can be checked against the organisers' column, and 21 planets give the solar system enough bodies while fitting the telescope's few dozen slots.

Prototype to settle it: not needed

## Consequences

- Definition in words on the Shortlist: best-estimate radius 0.5 to 1.6 Earth radii, best-estimate starlight inside its own star's habitable zone (Kopparapu 2014), star 2,300 to 7,500 K.
- All 21 are ranked. The funnel is nested, each stage a subset of the one before: 6,470 planets, 1,207 rocky-sized, 21 of those in their zone (188 in zone at any size, named in the stage's label), 21 of those with a star in range; 6,449 dropped plus 21 kept make 6,470.
- The 3 disputed planets (GJ 667 C f, GJ 667 C e, Kepler-186 f) stay in the list, marked disputed; their tier is set in the verdicts decision.
- The 3 TRAPPIST-1 planets stay in, flagged because their star is cooler than the zone model was fitted for (HZModelRange Extrapolated); the headline caveat names who leads without them.
- The method page shows whether the top picks hold under at least two other definitions (for example the strict 6 and the 18 without disputed planets).
