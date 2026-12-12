# 0008. Show each range against its limits, with the chance it lies inside

- Status: Accepted (the recommendation)
- Area: How uncertainty is shown · Reversibility: easy · Call: product
- Date: 2026-12-08

## Context

The brief asks how certain each candidate's key measurements are, raising the question of whether split-normal chances add clarity beyond raw intervals. On the starter dataset, the 7 planets the interval check calls Partly in zone range from 54% to 83% chance in zone, and Kepler-1649 c, Entirely in zone on its one-sigma range, keeps an 8% chance of being too cold.

## Options

| Option | Tradeoff |
|---|---|
| **Ranges + chance numbers** (chosen, recommended) | Separates near-certain from coin-flip planets and exposes the one-sigma limit of 'entirely'; one formula and one stated assumption. |
| Ranges only | Nothing to explain beyond the drawing; 'Partly' stays one undifferentiated word. |
| Ranges + score and rank intervals | Gives the similarity score an uncertainty; more DAX for a score the tiers already demote. |

## Decision

Ranges + chance numbers. The evidence shows the numbers change what a reader concludes, at the cost of one formula already reproduced in pandas.

Prototype to settle it: not needed

## Consequences

- Chance below a limit L for a value with mode mu and errors s_lo, s_hi (absolute values): if L <= mu, 2 s_lo / (s_lo + s_hi) x PHI((L - mu) / s_lo); else 1 - 2 s_hi / (s_lo + s_hi) x (1 - PHI((L - mu) / s_hi)); PHI is NORM.S.DIST(z, TRUE).
- Chance in zone = P(starlight below the hot edge HZInnerFlux) - P(starlight below the cold edge HZOuterFlux); chance rocky-sized = P(radius below 1.6) - P(radius below 0.5). Both are calculated columns, checked to lie in [0, 1] and against the pandas recount.
- An error of 0 or a missing error gives no chance, never 100%; as amended on 12 Dec 2026 below, a literal 0 error is labelled as given as 0 (never 100%), while truly blank errors stay labelled not recorded (and estimated radii with blank errors stay range unknown).
- The ranked table's zone column shows the chance as a percentage with a word band (for example likely, 83% for TOI-700 d, whose 0.825 is rounded once); the planet-file panel shows both chances beside the drawn ranges.
- The method page states the assumptions: split-normal shape from the catalogue's one-sigma errors, errors treated as independent (radius and starlight share the star's radius error), zone edges taken as exact.
- Score intervals, rank intervals and rank-stability redraws are not built.

## Amendment (2026-12-12)

In the starter `FactPlanet.csv`, 39 planets (all with `InsolationSource = Measured`, including Kepler-62 f with `Insolation = 0.5`, `InsolationUpper = 0.0`, `InsolationLower = 0.0`) carry literal `0.0` errors, while 1,093 planets with insolation (plus 596 with no insolation) have truly blank error fields.

Updated on 12 Dec 2026: label exactly what the data gives without claiming more than it shows.

- A literal `0.0` error is labelled as given by the source: `error given as 0` on The method's zone strip, in The Shortlist table's Zone chance column and on the Planet card, `Starlight error given as 0` in The Shortlist's data-gap bars and dossier note, and `Zone: error given as 0, at 0.59 from hot` on the dossier.
- Truly blank errors stay labelled `not recorded` (and the 9 estimated radii with blank errors stay `range unknown`).
- A zero-width range still produces no numeric zone chance (`ChanceInZone` stays blank, never `100%`), and no number, rank, tier (`Re-measure first`, rank 11), route or tab order changes.
