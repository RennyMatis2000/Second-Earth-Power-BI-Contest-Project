# Data audit

Written by `checks/audit.py`; do not edit it by hand. Rerun it with `uv run python checks/audit.py`. `checks/test_audit.py` fails while this file differs from a fresh run, and while the Earth Similarity parity shows any mismatch.

Inputs: the organisers' starter CSVs in `data/starter/earth2_csv/` (SHA-256 `c78d2f767c3331a0fdcf2c3f6527544e8cf7c5c5ee9dcbc389073a9afd6248c2`, the `csv_hash()` of `checks/recount.py`), the TMDL in `report/SecondEarth.SemanticModel/definition/`, and the committed DAX export `checks/dax-results.json`, whose model hash `checks/test_recount.py` checks.

Each table gives the audited value, the expected figure where one was written down (in docs/decisions/architecture.md, a decision record, the starter's Data Dictionary, or the starter CSV profile), and what produced the audited value: a function in `checks/audit.py`, or a query in `checks/dax/` compared in that section's function. 2 early figures differed from the raw CSVs; each is explained under Notes on early figures.

## Tables and grain

One row of FactPlanet is one planet; the Solar System sits in its own table.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| DimDiscovery rows | 139 | 139 (architecture.md, Starter tables; agrees) | `grain()` |
| DimStar rows | 4,862 | 4,862 (architecture.md, Starter tables; agrees) | `grain()` |
| DimYear rows | 35 | 35 (architecture.md, Starter tables; agrees) | `grain()` |
| FactPlanet rows | 6,470 | 6,470 (architecture.md, Starter tables; agrees) | `grain()` |
| RefSolarSystem rows | 8 | 8 (architecture.md, Starter tables; agrees) | `grain()` |
| FactPlanet has one row per planet (PlanetKey and PlanetName both unique) | yes | yes (architecture.md, Starter tables; agrees) | `grain()` |
| DimStar has one row per star (StarKey unique) | yes | none written | `grain()` |
| Stars with at least one planet | 4,862 | none written | `grain()` |
| DimDiscovery has one row per method, facility and telescope | yes | yes (architecture.md, Starter tables; agrees) | `grain()` |
| DimYear years | 1992 to 2026 | none written | `grain()` |
| Last year of Early ground surveys | 2008 | 2008 (architecture.md, Starter tables; agrees) | `grain()` |
| Kepler era | 2009 to 2017 | 2009 to 2017 (architecture.md, Starter tables; agrees) | `grain()` |
| First year of the TESS era | 2018 | 2018 (architecture.md, Starter tables; agrees) | `grain()` |
| RefSolarSystem has one row per Solar System planet | yes | none written | `grain()` |
| Snapshot dates in FactPlanet | 2026-11-15 | none written | `grain()` |

## The starter model, from the TMDL

Relationships among the starter's tables as `report/SecondEarth.SemanticModel/definition/relationships.tmdl` states them (TMDL leaves out the defaults: many to one, single direction, active), and the measures the starter's tables carry. Row counts in the model come from `checks/dax/audit-rows.dax` in the committed export.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Relationships among the starter's tables | 4 | 3 (architecture.md, Starter tables; differs) | `model()` |
| FactPlanet is many-to-one to DimStar, DimDiscovery and DimYear, filtered from the dimension | yes | yes (architecture.md, Starter tables; agrees) | `model()` |
| Desktop's auto date/time is on (model.tmdl) | yes | none written | `model()` |
| Measures on the starter's tables | none | none written | `model()` |
| RefSolarSystem takes part in a relationship | no | no (the starter's Data Dictionary; agrees) | `model()` |
| FactPlanet rows whose StarKey is missing from DimStar | 0 | none written | `model()` |
| FactPlanet rows whose DiscoveryKey is missing from DimDiscovery | 0 | none written | `model()` |
| FactPlanet rows whose DiscoveryYear is missing from DimYear | 0 | none written | `model()` |
| Every starter table has as many rows in the refreshed model as in its CSV | yes | none written | `checks/dax/audit-rows.dax`, compared in `model()` |

Produced by `model()`:

| From | To | Cardinality | Filter direction | Active |
|---|---|---|---|---|
| FactPlanet[DiscoveryKey] | DimDiscovery[DiscoveryKey] | many to one | single, from the one side | yes |
| FactPlanet[DiscoveryYear] | DimYear[Year] | many to one | single, from the one side | yes |
| FactPlanet[SnapshotDate] | LocalDateTable_4ff5ac37-315b-413e-9e42-c7fc36e36e8a[Date] | many to one | single, from the one side | yes |
| FactPlanet[StarKey] | DimStar[StarKey] | many to one | single, from the one side | yes |

Produced by `model()`:

| Table | Rows in the CSV | Rows in the model |
|---|---|---|
| DimDiscovery | 139 | 139 |
| DimStar | 4,862 | 4,862 |
| DimYear | 35 | 35 |
| FactPlanet | 6,470 | 6,470 |
| RefSolarSystem | 8 | 8 |

## Fields and data quirks

No column records whether a planet transits; only the discovery method hints at it. Every Lower error column holds negative numbers or 0, so every rule takes its absolute value.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Columns whose name mentions transit, in all five tables | none | none (starter CSV profile; agrees) | `quirks()` |
| Baseline planets found by transit | 12 | 12 (starter CSV profile; agrees) | `quirks()` |
| Those are exactly the baseline planets with a measured radius | yes | yes (starter CSV profile; agrees) | `quirks()` |
| Baseline planets found by radial velocity | 9 | 9 (starter CSV profile; agrees) | `quirks()` |
| All of those have an estimated radius | yes | yes (starter CSV profile; agrees) | `quirks()` |
| RadiusEarthLower values below 0 | 4,488 | 4,488 (starter CSV profile; agrees) | `quirks()` |
| InsolationLower values below 0 | 4,742 | 4,742 (starter CSV profile; agrees) | `quirks()` |
| Values above 0 in any Lower column | 0 | 0 (architecture.md, Starter tables; agrees) | `quirks()` |
| Planets whose starlight error is given as 0 on both sides | 39 | 39 (0008-uncertainty.md; agrees) | `quirks()` |
| Of those, planets whose starlight is itself 0 | 27 | none written | `quirks()` |
| Planets with no starlight value | 596 | 596 (0008-uncertainty.md; agrees) | `quirks()` |
| Planets with a recorded starlight error whose lower bound is 0 or below | 6 | 5 (architecture.md, Calculated columns; differs) | `quirks()` |
| Those planets | AB Aur b, EPIC 201757695.02, HD 187085 b, HD 96127 b, Kepler-160 d, TIC 393818343 b | none written | `quirks()` |
| Planets with a recorded starlight range but no zone edges | 19 | 19 (architecture.md, Calculated columns; agrees) | `quirks()` |
| Radii recorded as a lower limit | 5 | none written | `quirks()` |
| Lower-limit radii that carry an error range | 2 | 2 (architecture.md, Calculated columns; agrees) | `quirks()` |
| Those planets | HD 219134 d, HD 219134 f | none written | `quirks()` |
| SizeBasis cells holding the text "None" (pandas reads them as missing by default) | 7 | none written | `quirks()` |
| HZStatus In zone | 188 | 188 (starter CSV profile; agrees) | `quirks()` |
| HZStatus Too hot | 5,248 | 5,248 (starter CSV profile; agrees) | `quirks()` |
| HZStatus Too cold | 397 | 397 (starter CSV profile; agrees) | `quirks()` |
| HZStatus Unknown | 637 | 637 (starter CSV profile; agrees) | `quirks()` |
| Stars with HZModelRange Within | 4,503 | 4,503 (starter CSV profile; agrees) | `quirks()` |
| Stars with HZModelRange No star temperature | 297 | 297 (starter CSV profile; agrees) | `quirks()` |
| Stars with HZModelRange Outside model range | 44 | 44 (starter CSV profile; agrees) | `quirks()` |
| Stars with HZModelRange Extrapolated | 18 | 18 (starter CSV profile; agrees) | `quirks()` |

Produced by `quirks()`:

| Lower column | Below 0 | Exactly 0 | Above 0 | Missing |
|---|---|---|---|---|
| OrbitalPeriodDaysLower | 5,612 | 2 | 0 | 856 |
| OrbitDistanceAULower | 3,993 | 45 | 0 | 2,432 |
| RadiusEarthLower | 4,488 | 3 | 0 | 1,979 |
| MassEarthLower | 3,125 | 3 | 0 | 3,342 |
| EccentricityLower | 1,940 | 13 | 0 | 4,517 |
| InsolationLower | 4,742 | 39 | 0 | 1,689 |
| EquilibriumTempKLower | 2,772 | 0 | 0 | 3,698 |

## The 21 baseline candidates

The organisers' IsBaselineCandidate column, its confidence grades and the counts behind the MissingReason table.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| IsBaselineCandidate planets | 21 | 21 (architecture.md, Definitions; agrees) | `baseline()` |
| Those are exactly the Rocky, In zone planets whose star has zone edges | yes | yes (the starter's Data Dictionary; agrees) | `baseline()` |
| CandidateConfidence High | 3 | 3 (starter CSV profile; agrees) | `baseline()` |
| CandidateConfidence Medium | 9 | 9 (starter CSV profile; agrees) | `baseline()` |
| CandidateConfidence Low | 9 | 9 (starter CSV profile; agrees) | `baseline()` |
| The High planets | Kepler-1649 c, Kepler-1229 b, Kepler-62 f | Kepler-1649 c, Kepler-1229 b, Kepler-62 f (starter CSV profile; agrees) | `baseline()` |
| Planets outside the baseline with a CandidateConfidence | 0 | none written | `baseline()` |
| Disputed planets (IsControversial) in all of FactPlanet | 58 | none written | `baseline()` |
| Disputed baseline planets | GJ 667 C f, Kepler-186 f, GJ 667 C e | GJ 667 C e, GJ 667 C f, Kepler-186 f (0002-definition.md; agrees) | `baseline()` |
| Baseline planets without the disputed ones | 18 | 18 (architecture.md, Definitions; agrees) | `baseline()` |
| Baseline planets whose zone edges are extrapolated (HZModelRange Extrapolated) | TRAPPIST-1 e, TRAPPIST-1 f, TRAPPIST-1 g | TRAPPIST-1 e, TRAPPIST-1 f, TRAPPIST-1 g (architecture.md, Calculated columns; agrees) | `baseline()` |
| Baseline planets around M stars | 17 | 17 (starter CSV profile; agrees) | `baseline()` |
| Baseline planets around K stars | 4 | 4 (starter CSV profile; agrees) | `baseline()` |
| Baseline planets around G stars | 0 | 0 (starter CSV profile; agrees) | `baseline()` |
| Nearest baseline planet, light years | Proxima Cen b, 4.2 | Proxima Cen b, 4.2 (starter CSV profile; agrees) | `baseline()` |
| Farthest baseline planet, light years | Kepler-442 b, 1,193.6 | Kepler-442 b, 1,193.6 (starter CSV profile; agrees) | `baseline()` |
| Missing reason: radius estimated from mass (RadiusSource Estimated) | 9 | 9 (architecture.md, MissingReason; agrees) | `baseline()` |
| Missing reason: starlight error given as 0 | 1 | 1 (architecture.md, MissingReason; agrees) | `baseline()` |
| Missing reason: mass only a minimum (MassType Msini) | 8 | 8 (architecture.md, MissingReason; agrees) | `baseline()` |
| Missing reason: mass estimated from radius (MassType M-R relationship) | 7 | 7 (architecture.md, MissingReason; agrees) | `baseline()` |
| Missing reason: mass only an upper limit (MassSource Upper limit) | LP 890-9 c, Kepler-62 f | Kepler-62 f, LP 890-9 c (architecture.md, MissingReason; agrees) | `baseline()` |
| Missing reason: zone edges extrapolated | 3 | 3 (architecture.md, MissingReason; agrees) | `baseline()` |

## Whole-range counts

Planets whose whole one-sigma range is rocky-sized and in their zone, counted two ways. The radius range runs from RadiusEarth minus the absolute lower error to RadiusEarth plus the upper error and must lie inside 0.5 to 1.6. The starlight range is built the same way from Insolation and must lie inside the star's HZOuterFlux to HZInnerFlux. A missing error or one given as 0 leaves no positive range, and an estimated radius never has one.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Whole range in zone and rocky by the organisers' flags (HZCertainty and RockyCertainty both Entirely) | 13 | 13 (starter CSV profile; agrees) | `whole_range()` |
| Of those, radius estimated (no error range, so they pass by default) | 7 | 7 (starter CSV profile; agrees) | `whole_range()` |
| By the flags, with a measured radius | 6 | 6 (0002-definition.md; agrees) | `whole_range()` |
| Those planets | Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, TRAPPIST-1 f, TRAPPIST-1 g, Kepler-62 f | Kepler-1649 c, Kepler-1229 b, Kepler-62 f, TRAPPIST-1 e, TRAPPIST-1 f, TRAPPIST-1 g (starter CSV profile; agrees) | `whole_range()` |
| The same without the extrapolated TRAPPIST-1 planets | 3 | 3 (0002-definition.md; agrees) | `whole_range()` |
| Whole range in zone and rocky by the range columns (both ranges recorded and inside the limits) | 5 | 5 (0005-verdicts.md; agrees) | `whole_range()` |
| Those planets | Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, TRAPPIST-1 f, TRAPPIST-1 g | none written | `whole_range()` |
| The same without the extrapolated TRAPPIST-1 planets | 2 | 2 (0005-verdicts.md; agrees) | `whole_range()` |
| Kepler-62 f counts by the flags but not by the ranges (its starlight error is given as 0) | yes | yes (architecture.md, Definitions; agrees) | `whole_range()` |

## Tiers, rank and chances

Tiers follow architecture.md's ActionTier rule, first match wins: Hold (disputed), Measure size first (radius estimated), Re-measure first (a starlight range past a zone edge, a radius range past 0.5 or 1.6, or an error missing or given as 0), else Observe now. ShortlistRank orders by tier, then Earth Similarity descending, then name. Chances use the split normal of 0008 on the one-sigma errors.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Observe now planets | 5 | 5 (architecture.md, Calculated columns; agrees) | `tiers()` |
| Re-measure first planets | 6 | 6 (architecture.md, Calculated columns; agrees) | `tiers()` |
| Measure size first planets | 7 | 7 (architecture.md, Calculated columns; agrees) | `tiers()` |
| Hold planets | 3 | 3 (architecture.md, Calculated columns; agrees) | `tiers()` |
| Observe now | Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, TRAPPIST-1 f, TRAPPIST-1 g | Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, TRAPPIST-1 f, TRAPPIST-1 g (architecture.md, Calculated columns; agrees) | `tiers()` |
| Hold | GJ 667 C f, Kepler-186 f, GJ 667 C e | GJ 667 C e, GJ 667 C f, Kepler-186 f (0002-definition.md; agrees) | `tiers()` |
| ShortlistRank 1 | Kepler-1649 c | Kepler-1649 c (architecture.md, Calculated columns; agrees) | `tiers()` |
| TRAPPIST-1 planets among ranks 2 to 5 | 3 | 3 (architecture.md, story sentences; agrees) | `tiers()` |
| Earth Similarity values shared by two or more candidates | 0.845, 0.897 | none written | `tiers()` |
| Shared values whose planets all fall in different tiers | 0.845, 0.897 | 0.845, 0.897 (architecture.md, Calculated columns; agrees) | `tiers()` |
| Kepler-1652 b's Re-measure rules | starlight range crosses the hot edge, radius range crosses 1.6 | starlight range crosses the hot edge, radius range crosses 1.6 (architecture.md, Calculated columns; agrees) | `tiers()` |
| TOI-700 d's Re-measure rules | starlight range crosses the hot edge | starlight range crosses the hot edge (architecture.md, story sentences; agrees) | `tiers()` |
| ChanceInZone, Kepler-1649 c | 0.918 (92%) | 0.918 (92%) (architecture.md, Calculated columns; agrees) | `tiers()` |
| ChanceInZone, TOI-700 d | 0.825 (83%) | 0.825 (83%) (architecture.md, Calculated columns; agrees) | `tiers()` |
| ChanceInZone, Kepler-62 f | none | none (architecture.md, Calculated columns; agrees) | `tiers()` |
| ChanceInZone, TOI-700 d, to 6 decimals | 0.825060 | none written | `tiers()` |
| Chance Kepler-1649 c is too cold (starlight below its cold edge) | 8% | 8% (0008-uncertainty.md; agrees) | `tiers()` |
| Partly in zone candidates with a ChanceInZone, and its range | 7, from 54% to 83% | 7, from 54% to 83% (0008-uncertainty.md; agrees) | `tiers()` |
| Candidates with no ChanceRocky | 9 | 9 (0008-uncertainty.md; agrees) | `tiers()` |
| Every chance lies between 0 and 1 | yes | yes (0008-uncertainty.md; agrees) | `tiers()` |

## Definitions

The five definitions of The Evidence. The two tier definitions rank by ShortlistRank; the others rank by Earth Similarity descending, and ties share a rank.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Action tiers: planets | 21 | 21 (architecture.md, Definitions; agrees) | `definitions()` |
| Tiers without disputed: planets | 18 | 18 (architecture.md, Definitions; agrees) | `definitions()` |
| Organisers' certainty flags with a measured radius: planets | 6 | 6 (architecture.md, Definitions; agrees) | `definitions()` |
| The same without TRAPPIST-1: planets | 3 | 3 (architecture.md, Definitions; agrees) | `definitions()` |
| Earth Similarity alone: planets | 21 | 21 (architecture.md, Definitions; agrees) | `definitions()` |
| Definitions under which Kepler-1649 c ranks first | 4 of 5 | 4 of 5 (architecture.md, story sentences; agrees) | `definitions()` |
| First under Earth Similarity alone | TOI-700 d | TOI-700 d (architecture.md, story sentences; agrees) | `definitions()` |
| Sharing rank 2 under Earth Similarity alone | Kepler-1649 c, GJ 3378 b | Kepler-1649 c, GJ 3378 b (architecture.md, Definitions; agrees) | `definitions()` |
| Planets ranked 1 to 3 under at least one definition (the matrix rows) | Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, TOI-700 d, Kepler-62 f, GJ 3378 b | Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, Kepler-62 f, TOI-700 d, GJ 3378 b (architecture.md, Definitions; agrees) | `definitions()` |

Produced by `definitions()`:

| Planet | Action tiers | Tiers without disputed | Organisers' certainty flags with a measured radius | The same without TRAPPIST-1 | Earth Similarity alone |
|---|---|---|---|---|---|
| Kepler-1649 c | 1 | 1 | 1 | 1 | 2 |
| TRAPPIST-1 e | 2 | 2 | 2 | out | 7 |
| Kepler-1229 b | 3 | 3 | 3 | 2 | 14 |
| TOI-700 d | 6 | 6 | out | out | 1 |
| Kepler-62 f | 11 | 11 | 4 | 3 | 15 |
| GJ 3378 b | 12 | 12 | out | out | 2 |

## The nested funnel

Each stage is a subset of the one before, by SizeClass, HZStatus and the star's temperature.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| All planets | 6,470 | 6,470 (architecture.md, funnel; agrees) | `funnel()` |
| Rocky-sized (SizeClass Rocky) | 1,207 | 1,207 (architecture.md, funnel; agrees) | `funnel()` |
| Of those, in their zone (HZStatus In zone) | 21 | 21 (architecture.md, funnel; agrees) | `funnel()` |
| Of those, star 2,300 to 7,500 K | 21 | 21 (architecture.md, funnel; agrees) | `funnel()` |
| Dropped: not rocky-sized | 5,256 | 5,256 (architecture.md, funnel; agrees) | `funnel()` |
| Dropped: size unknown | 7 | 7 (architecture.md, funnel; agrees) | `funnel()` |
| Dropped: too hot | 1,103 | 1,103 (architecture.md, funnel; agrees) | `funnel()` |
| Dropped: too cold | 3 | 3 (architecture.md, funnel; agrees) | `funnel()` |
| Dropped: zone unknown | 80 | 80 (architecture.md, funnel; agrees) | `funnel()` |
| Dropped: star outside 2,300 to 7,500 K | 0 | 0 (architecture.md, funnel; agrees) | `funnel()` |
| Zone-unknown rocky planets whose star's temperature lies outside 2,300 to 7,500 K | KOI-55 b, KOI-55 c | KOI-55 b, KOI-55 c (architecture.md, funnel; agrees) | `funnel()` |
| Dropped in all | 6,449 | 6,449 (0002-definition.md; agrees) | `funnel()` |
| Dropped plus kept | 6,470 | 6,470 (0002-definition.md; agrees) | `funnel()` |
| In their zone at any size | 188 | 188 (architecture.md, funnel; agrees) | `funnel()` |
| The kept planets are exactly the baseline candidates | yes | yes (0002-definition.md; agrees) | `funnel()` |

## Census numbers

Discovery methods and the period against radius plot.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Share of planets found by transit | 74% | 74% (architecture.md, story sentences; agrees) | `census()` |
| Found by Transit | 4,799 | 4,799 (starter CSV profile; agrees) | `census()` |
| Found by Radial Velocity | 1,205 | 1,205 (starter CSV profile; agrees) | `census()` |
| Found by Microlensing | 294 | 294 (starter CSV profile; agrees) | `census()` |
| Found by Imaging | 98 | 98 (starter CSV profile; agrees) | `census()` |
| Found by the other methods | 74 | 74 (starter CSV profile; agrees) | `census()` |
| Planets with both a period and a radius (plotted on period against radius) | 6,067 | 6,067 (architecture.md, Pages; agrees) | `census()` |
| Not plotted: no period, radius known | 353 | 353 (architecture.md, Measures; agrees) | `census()` |
| Not plotted: no radius, period known | 47 | 47 (architecture.md, Measures; agrees) | `census()` |
| Not plotted: neither | 3 | 3 (architecture.md, Measures; agrees) | `census()` |
| Not plotted in all | 403 | 403 (architecture.md, Measures; agrees) | `census()` |

## Solar System rows

RefSolarSystem holds the Solar System's eight planets and takes part in no relationship, so they never inflate a planet count.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Solar System planet names that also appear in FactPlanet | none | none (architecture.md, Starter tables; agrees) | `solar_system()` |
| HZInnerFlux on every row (hot edge) | 1.107 | 1.107 (architecture.md, Starter tables; agrees) | `solar_system()` |
| HZOuterFlux on every row (cold edge) | 0.356 | 0.356 (architecture.md, Starter tables; agrees) | `solar_system()` |
| Earth's EarthSimilarity | 1.000 | 1.000 (architecture.md, Starter tables; agrees) | `solar_system()` |
| Venus's EarthSimilarity | 0.778 | 0.778 (architecture.md, Starter tables; agrees) | `solar_system()` |
| Rows whose stored EarthSimilarity the formula reproduces within 0.0005 | 8 | none written | `solar_system()` |
| Earth's HZPosition | 0.09 | 0.09 (architecture.md, Terms; agrees) | `solar_system()` |
| Mars's HZPosition | 0.83 | 0.83 (architecture.md, Terms; agrees) | `solar_system()` |
| Zone inner edge for the Sun, SQRT(1 / HZInnerFlux), AU | 0.950 | 0.950 (architecture.md, Calculated tables; agrees) | `solar_system()` |
| Zone outer edge for the Sun, SQRT(1 / HZOuterFlux), AU | 1.676 | 1.676 (architecture.md, Calculated tables; agrees) | `solar_system()` |
| Earth's orbit placed from its HZPosition, AU | 1.000 | 1.000 (architecture.md, Calculated tables; agrees) | `solar_system()` |
| Mars's orbit placed from its HZPosition, AU | 1.524 | 1.524 (architecture.md, Calculated tables; agrees) | `solar_system()` |
| Both land within 0.001 AU of their OrbitDistanceAU | yes | yes (architecture.md, Calculated tables; agrees) | `solar_system()` |

Produced by `solar_system()`:

| Planet | Orbit, AU | Radius | Starlight | HZStatus | HZPosition | EarthSimilarity | IsBaselineCandidate |
|---|---|---|---|---|---|---|---|
| Mercury | 0.387 | 0.383 | 6.6769 | Too hot | -1.584 | 0.389 | no |
| Venus | 0.723 | 0.949 | 1.9130 | Too hot | -0.482 | 0.778 | no |
| Earth | 1.000 | 1.000 | 1.0000 | In zone | 0.090 | 1.000 | yes |
| Mars | 1.524 | 0.532 | 0.4306 | In zone | 0.832 | 0.645 | yes |
| Jupiter | 5.203 | 11.210 | 0.0369 | Too cold | 2.998 | 0.116 | no |
| Saturn | 9.537 | 9.450 | 0.0110 | Too cold | 4.065 | 0.103 | no |
| Uranus | 19.190 | 4.010 | 0.0027 | Too cold | 5.303 | 0.178 | no |
| Neptune | 30.070 | 3.880 | 0.0011 | Too cold | 6.095 | 0.180 | no |

## Earth Similarity parity

The formula is the one the starter's Data Dictionary publishes, 1 - SQRT(0.5 x (((R - 1) / (R + 1))^2 + ((S - 1) / (S + 1))^2)), with R = RadiusEarth and S = Insolation. `checks/dax/audit-esi.dax` evaluates it, unrounded, for every scored planet in the refreshed model; `recount.audit_esi()` computes it in pandas from the CSVs; this audit compares both with the starter's EarthSimilarity column. The starter stores the score rounded to 3 decimals, so a faithful reproduction lies within half a unit of the third decimal of the stored value. That makes 0.0005 the tolerance against the stored column; a wider gap would mean a different formula. DAX and pandas compute the same unrounded doubles, so they are held to 1e-9, the tolerance `checks/test_recount.py` applies to every registered number.

| What | Audited | Expected | Produced by |
|---|---|---|---|
| Scored planets (EarthSimilarity not blank) | 5,835 | 5,835 (architecture.md, Verification; agrees) | `esi_parity()` |
| Planets with both a radius and a starlight value | 5,835 | none written | `esi_parity()` |
| Scored planets missing a radius or a starlight value | 0 | none written | `esi_parity()` |
| Planets with both values but no score | 0 | none written | `esi_parity()` |
| Rows in the DAX export | 5,835 | none written | `checks/dax/audit-esi.dax`, compared in `esi_parity()` |
| Scored planets missing from the export, or exported but not scored | 0 | none written | `checks/dax/audit-esi.dax`, compared in `esi_parity()` |
| Mismatches, pandas against the stored column (more than 0.0005 apart) | 0 | 0 (the starter's Data Dictionary; agrees) | `esi_parity()` |
| Largest gap, pandas against the stored column | 0.0004999 | none written | `esi_parity()` |
| Mismatches, DAX against the stored column (more than 0.0005 apart) | 0 | 0 (the starter's Data Dictionary; agrees) | `checks/dax/audit-esi.dax`, compared in `esi_parity()` |
| DAX values that equal the stored value once rounded to 3 decimals | 5,835 | none written | `checks/dax/audit-esi.dax`, compared in `esi_parity()` |
| Mismatches, DAX against pandas (more than 1e-9 apart) | 0 | 0 (the starter's Data Dictionary; agrees) | `checks/dax/audit-esi.dax`, compared in `esi_parity()` |
| DAX and pandas agree on every planet within 1e-12 | yes | none written | `checks/dax/audit-esi.dax`, compared in `esi_parity()` |

## The 21 candidates as the tiers rank them

Radius and starlight are relative to Earth, each with its one-sigma range; zone edges run from the cold edge (HZOuterFlux) to the hot edge (HZInnerFlux).

Produced by `candidate_table()`:

| Rank | Planet | Tier | Earth Similarity | Radius | Starlight | Zone edges | Chance in zone | Chance rocky | Re-measure rules | Confidence | Zone model | Class | Light years |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Kepler-1649 c | Observe now | 0.897 | 1.060 (0.960 to 1.210) | 0.750 (0.448 to 0.782) | 0.239 to 0.926 | 0.918 (92%) | 1.000 (100%) |  | High | Within | M | 300.7 |
| 2 | TRAPPIST-1 e | Observe now | 0.845 | 0.920 (0.908 to 0.933) | 0.646 (0.621 to 0.671) | 0.222 to 0.912 | 1.000 (100%) | 1.000 (100%) |  | Medium | Extrapolated | M | 40.5 |
| 3 | Kepler-1229 b | Observe now | 0.750 | 1.400 (1.270 to 1.510) | 0.524 (0.474 to 0.578) | 0.256 to 0.939 | 1.000 (100%) | 0.968 (97%) |  | High | Within | K | 865.9 |
| 4 | TRAPPIST-1 f | Observe now | 0.677 | 1.045 (1.033 to 1.058) | 0.373 (0.359 to 0.388) | 0.222 to 0.912 | 1.000 (100%) | 1.000 (100%) |  | Medium | Extrapolated | M | 40.5 |
| 5 | TRAPPIST-1 g | Observe now | 0.575 | 1.129 (1.116 to 1.144) | 0.252 (0.242 to 0.262) | 0.222 to 0.912 | 0.999 (100%) | 1.000 (100%) |  | Medium | Extrapolated | M | 40.5 |
| 6 | TOI-700 d | Re-measure first | 0.925 | 1.145 (1.119 to 1.177) | 0.850 (0.750 to 0.940) | 0.246 to 0.931 | 0.825 (83%) | 1.000 (100%) | starlight range crosses the hot edge | Medium | Within | M | 101.5 |
| 7 | LP 890-9 c | Re-measure first | 0.885 | 1.367 (1.328 to 1.422) | 0.906 (0.880 to 0.932) | 0.229 to 0.919 | 0.692 (69%) | 1.000 (100%) | starlight range crosses the hot edge | Medium | Within | M | 105.8 |
| 8 | Kepler-442 b | Re-measure first | 0.822 | 1.340 (1.160 to 1.450) | 0.660 (0.250 to 0.890) | 0.281 to 0.968 | 0.708 (71%) | 0.993 (99%) | starlight range crosses the cold edge | Medium | Within | K | 1,193.6 |
| 9 | Kepler-1652 b | Re-measure first | 0.821 | 1.600 (1.420 to 1.780) | 0.810 (0.680 to 0.970) | 0.251 to 0.935 | 0.761 (76%) | 0.500 (50%) | starlight range crosses the hot edge, radius range crosses 1.6 | Medium | Within | M | 821.9 |
| 10 | TOI-715 b | Re-measure first | 0.793 | 1.550 (1.486 to 1.614) | 0.670 (0.470 to 0.820) | 0.235 to 0.923 | 0.944 (94%) | 0.783 (78%) | radius range crosses 1.6 | Medium | Within | M | 138.3 |
| 11 | Kepler-62 f | Re-measure first | 0.735 | 1.410 (1.340 to 1.480) | 0.500 (error given as 0) | 0.306 to 1.009 | error given as 0 | 0.997 (100%) | starlight error given as 0 | High | Within | K | 981.3 |
| 12 | GJ 3378 b | Measure size first | 0.897 | 1.320 (range unknown) | 0.910 (0.820 to 1.000) | 0.242 to 0.928 | 0.581 (58%) | range unknown |  | Low | Within | M | 25.2 |
| 13 | GJ 1002 b | Measure size first | 0.860 | 1.030 (range unknown) | 0.670 (0.631 to 0.709) | 0.234 to 0.922 | 1.000 (100%) | range unknown |  | Low | Within | M | 15.8 |
| 14 | Wolf 1069 b | Measure size first | 0.849 | 1.080 (range unknown) | 0.652 (0.625 to 0.681) | 0.237 to 0.925 | 1.000 (100%) | range unknown |  | Low | Within | M | 31.3 |
| 15 | Proxima Cen b | Measure size first | 0.845 | 1.020 (range unknown) | 0.641 (0.576 to 0.706) | 0.230 to 0.920 | 1.000 (100%) | range unknown |  | Low | Within | M | 4.2 |
| 16 | GJ 1061 d | Measure size first | 0.816 | 1.160 (range unknown) | 0.600 (0.500 to 0.700) | 0.232 to 0.921 | 0.999 (100%) | range unknown |  | Low | Within | M | 12.0 |
| 17 | Teegarden's Star c | Measure size first | 0.659 | 1.020 (range unknown) | 0.350 (0.330 to 0.370) | 0.234 to 0.923 | 1.000 (100%) | range unknown |  | Low | Within | M | 12.5 |
| 18 | GJ 1002 c | Measure size first | 0.581 | 1.100 (range unknown) | 0.257 (0.242 to 0.272) | 0.234 to 0.922 | 0.941 (94%) | range unknown |  | Low | Within | M | 15.8 |
| 19 | GJ 667 C f | Hold | 0.764 | 1.450 (range unknown) | 0.563 (0.445 to 0.681) | 0.243 to 0.929 | 0.996 (100%) | range unknown |  | Low | Within | M | 23.6 |
| 20 | Kepler-186 f | Hold | 0.615 | 1.170 (1.090 to 1.250) | 0.300 (0.150 to 0.400) | 0.255 to 0.939 | 0.541 (54%) | 1.000 (100%) |  | Medium | Within | K | 579.2 |
| 21 | GJ 667 C e | Hold | 0.599 | 1.450 (range unknown) | 0.302 (0.241 to 0.364) | 0.243 to 0.929 | 0.834 (83%) | range unknown |  | Low | Within | M | 23.6 |

## Notes on early figures

- Relationships among the starter's tables: initial figure 3 in architecture.md, Starter tables, audited 4. The audit is right. Desktop's auto date/time is on in the starter, so besides the three expected relationships the model relates FactPlanet[SnapshotDate] to the hidden LocalDateTable Desktop generates. It changes nothing the report shows, since every planet has the same snapshot date, and the starter-unchanged test keeps it as it is. architecture.md was updated to name all four.
- Planets with a recorded starlight error whose lower bound is 0 or below: initial figure 5 in architecture.md, Calculated columns, audited 6. The audit is right under architecture.md's own rule: StarlightLo is blank only when an error is missing or 0, so a planet with a recorded error whose lower bound lands exactly on 0 (TIC 393818343 b, whose lower error equals its starlight) counts as well. The early estimate used a strict below-zero test. None of these planets is a baseline candidate, so no column or tier changes. architecture.md was updated to give the audited count.
