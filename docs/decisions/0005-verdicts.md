# 0005. Judge candidates in four ordered action tiers, then rank by Earth Similarity within each

- Status: Accepted (the recommendation)
- Area: Verdict rules and ranking · Reversibility: medium · Call: product
- Date: 2026-12-08

## Context

The Board needs to know what to do with each planet, not only how good it looks. The organisers' CandidateConfidence rates Kepler-62 f High although its starlight error is unrecorded (stored as 0), and its Medium mixes TOI-700 d, whose starlight range just crosses the hot edge, with the TRAPPIST-1 planets, whose ranges sit inside a zone extrapolated for a star cooler than the model. The brief does not say whether the telescope reads atmospheres by transit or images planets directly.

## Options

| Option | Tradeoff |
|---|---|
| **Four action tiers** (chosen, recommended) | Clear, explainable rules that name the next measurement; four rules to write and check. |
| Organisers' High/Medium/Low | No rules to write, but High includes an unrecorded error and Medium mixes different problems. |
| One multiplied score | One sortable number; depends on the split-normal chances and copies an existing entry. |

## Decision

Four action tiers. Each tier tells the Board what to do next, the rules come straight from the dataset's own columns, and the ordering puts measured certainty ahead of a similarity score that carries no uncertainty.

Prototype to settle it: not needed

## Consequences

- Rules are checked in order and the first match wins. 1 Hold: IsControversial is true. 2 Measure its size first: RadiusSource is Estimated (size from mass, not known to transit). 3 Re-measure first: the starlight one-sigma range crosses a zone edge, the radius range crosses 0.5 or 1.6, or the starlight error is 0 (unrecorded). 4 Observe now: everything else, which means a measured size with the whole range rocky and in zone.
- On the starter dataset this gives Hold 3 (GJ 667 C f, GJ 667 C e, Kepler-186 f), Measure its size first 7, Re-measure first 6 (TOI-700 d, LP 890-9 c, Kepler-442 b, Kepler-1652 b, TOI-715 b, Kepler-62 f) and Observe now 5 (Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, TRAPPIST-1 f, TRAPPIST-1 g); the automated recount verifies these counts.
- Rank is tier order (Observe now first, Hold last), then Earth Similarity descending; Kepler-1649 c ranks first with or without TRAPPIST-1.
- Each Re-measure planet names the measurement that would settle it (for example TOI-700 d: starlight, which crosses the hot edge).
- TRAPPIST-1 planets carry a visible flag that their zone edges are extrapolated (HZModelRange), and the headline caveat states it.
- Every tier shows as a word and a shape, never colour alone.
- Distance in light years and transit (yes, or not known) are table columns and are not scored; one measure-written sentence states the near-but-unmeasured against far-but-measured trade-off for the Board.
- The method page states the assumption that a measured radius means the planet transits, which holds for all 21 in this data.

## Wording note (2026-12-12)

Updated on 12 Dec 2026: replace the Shortlist dossier label "To settle:" and the Planet card's "Next:" / "Next measurement:" with "Evidence needed:", paired with parallel noun phrases across the four tiers (`none before observing` for Observe now, `starlight`, `radius`, or `starlight and radius` for Re-measure first, `radius, from a transit` for Measure size first, and `confirmation it exists` for Hold). The purpose stays the same (stating what would settle each verdict), phrased in analytical report language rather than as a to-do list.
