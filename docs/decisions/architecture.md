# Architecture: Find Us a Second Earth

A Power BI report of three pages, plus one hidden tooltip page, built on the organisers' starter semantic model. Everything added is DAX (calculated columns, calculated tables, measures) and PBIR pages; an independent Python recount checks every number the pages show. This note documents the repository architecture: folders, tables, columns, measures, page grids, theme tokens and automated checks. Numbers quoted here are recounted from the starter CSVs in [docs/data-audit.md](../data-audit.md) and verified by `checks/recount.py`.

## Overview

```mermaid
flowchart LR
  subgraph Starter["Starter model, unchanged (0001)"]
    FP[FactPlanet 6,470]
    DS[DimStar 4,862]
    DD[DimDiscovery]
    DY[DimYear]
    RS[RefSolarSystem 8]
  end
  subgraph Added["Added in DAX"]
    CC[Calculated columns<br/>tier, rank, ranges, chances]
    CT[Calculated tables<br/>seats, slices, outlines, lookups]
    ME[Measures<br/>headlines, planet file, alt text]
  end
  subgraph Pages["PBIR report, 3 pages (0010)"]
    P1[The Census]
    P2[The Shortlist]
    P3[The method]
  end
  FP --> CC
  DS --> CC
  RS --> CT
  CC --> CT
  CC --> ME
  CT --> ME
  ME --> P1
  ME --> P2
  ME --> P3
  CSV[(Starter CSVs)] --> RC[checks/recount.py<br/>pandas]
  ME -. DAX queries .-> DT[Power BI Desktop]
  DT -. checks/run_dax.ps1 + write_results.py .-> DR[checks/dax-results.json<br/>with model hash]
  RC --> PT{pytest}
  DR --> PT
  P2 -. PBIR files .-> LT[report lint and contrast tests]
  LT --> PT
```

How the parts fit, each with the record behind it:

- The starter model stays identical in its tables, columns and Power Query ([0001](0001-build-format.md)). The report is a PBIP project: the model as TMDL text, the pages as PBIR JSON. Desktop is the only renderer.
- Calculated columns on `FactPlanet` hold every per-planet value that never changes with a click: the action tier and rank ([0005](0005-verdicts.md)), the error ranges and the split-normal chances ([0008](0008-uncertainty.md)).
- Calculated tables hold geometry and small label lists: The Census's slices and dividers, The Shortlist's seats, ranges and flags, The method's circle outlines and the Sun's planets on every chart ([0010](0010-orbits-redesign.md)); the lookups feed the funnel, the rank-by steps and the rankings.
- Measures hold everything that changes with selection: the page headlines, the planet file, alt text and the "not plotted" notes.
- Three pages and one hidden tooltip page, each built with Power BI visuals over static backdrops where needed ([0010](0010-orbits-redesign.md), which replaces [0009](0009-redesign.md)'s page plan, theme and colour-blind switch). The starter's four pages stay deleted.
- Nine guardrail checks: [0007](0007-guardrails.md)'s seven, plus per-page word limits and shared layout and interaction rules ([guardrails.md](guardrails.md)). With the PBIP open in Power BI Desktop, `checks/run_dax.ps1` runs every registered DAX query and `checks/write_results.py` writes `checks/dax-results.json` with a hash of the TMDL model; `checks/recount.py` independently recomputes every number from the starter CSVs, and `pytest` compares the two alongside the lint, contrast and structural checks.

### Titles and decks

Each page opens with a header: a sentence title with its number at 34 pt and a grey deck at 18 pt ([0010](0010-orbits-redesign.md)). Measures compute every number in them.

| Page | Title | Deck |
|---|---|---|
| The Census, by star type (the default) | 5,248 of 5,790 placed planets orbit too close to their star for liquid water | Green band: habitable zone. White rings: Venus, Earth, Mars orbits. White discs: 21 rocky in-zone (0.32% of 6,470). |
| The Census, by distance | 3,826 of 5,775 placed planets lie more than 500 light years away | the same |
| The Shortlist | 5 of the 21 are ready to observe now, Kepler-1649 c first | Ranked by action tier, then Earth similarity; certainty ranges and missing data set what to observe first. |
| The method | Three tests narrow 6,470 planets to 21 | Each circle holds the planets that pass one test; its area is their number |

## Modules

```
second-earth-powerbi/
  README.md                         portfolio README: findings with numbers, page screenshots, rerun commands
  pyproject.toml  uv.lock           Python analysis and test dependencies (pandas, DuckDB, Pillow, SciPy, pytest, ruff, zizmor)
  report/
    SecondEarth.pbip
    SecondEarth.SemanticModel/      TMDL: definition/tables/*.tmdl, relationships.tmdl
      .pbi/cache.abf                imported starter data, git-ignored
    SecondEarth.Report/             PBIR: definition/pages/<page>/page.json, visuals/<id>/visual.json
      StaticResources/RegisteredResources/
        second-earth-theme.json     the Power BI theme
        census-ring.png             static habitable-zone backdrop for The Census
        three-tests-ink-circle.png  static Euler backdrop for The method
  theme/roles.json                  colour tokens by role and the pairs the contrast test checks
  checks/                           Python & PowerShell: audit, recount, DAX runner, registry, tests
    audit.py                        writes docs/data-audit.md
    colour_vision.py                simulates protanopia, deuteranopia and greyscale renders
    recount.py                      pandas: one function per registered visual, plus the sanity checks
    recount_<page>.py               each page's recount functions, which recount.py imports
    numbers/<page>.json             registry: visible visual -> DAX query file -> recount function, one file per page
    decorative/<page>.json          visuals that are decorative layers, each with its reason; out of tab order, no alt text
    static_text/<page>.json         the only digits allowed in the page's static text boxes
    keyboard/<page>.json            every table the keyboard-only run walks, under "tables", with the ranks it reaches
    regions/<page>.json             the page's named regions and their boxes
    dax/<id>.dax                    EVALUATE queries run against the open Power BI Desktop model, including audit-esi.dax
    dax-results.json                exported values plus model_hash, committed
    recount-results.json            recount values plus csv_hash, committed, so tests compare without the CSVs
    write_results.py                hashes the TMDL and writes dax-results.json from query output
    run_dax.ps1                     DAX query runner over the ADOMD client in Power BI Desktop's bin folder
    baseline/starter-tmdl.json      starter columns and partitions at the first PBIP save
    fab-inspector-rules.json        PBIR inspection rule set
    conftest.py                     the `starter` marker: skipped in CI without the CSVs, failed locally without them
    test_*.py                       the guardrail tests
  docs/
    data-audit.md  accessibility.md  writeup.md  decisions/
  images/
    the-census.png  census-by-distance.png  census-sun-like-stars.png  the-shortlist.png  shortlist-proxima-cen-b.png  the-method.png
  data/starter/                     organisers' .pbix and CSVs, git-ignored
```

| Module | Owns | May read or import |
|---|---|---|
| `report/*.SemanticModel` | the starter tables (frozen) and every added column, table and measure | nothing outside the model; no Power Query edits |
| `report/*.Report` | pages, visuals, interactions, tab order, alt-text bindings, the registered theme and static backdrop images | measures and columns of the model; PBIR JSON following Power BI Desktop's saved schema ([0001](0001-build-format.md)) |
| `theme/roles.json` | the single list of colours by role | nothing; the theme JSON and every hex in PBIR and TMDL must come from it |
| `checks/` | the audit, the recount, the DAX query runner (`run_dax.ps1`), the registry, the export format and every guardrail test | the starter CSVs, the TMDL and PBIR files as text, `theme/roles.json`, `checks/dax-results.json`, and the live local Power BI Desktop model via ADOMD |
| `docs/`, `images/`, `README.md` | the data audit, accessibility record, write-up, decision records, rendered page screenshots and portfolio README | outputs of `checks/` and Power BI Desktop renders |

Guardrail enforcers ([guardrails.md](guardrails.md)): `checks/test_no_comments.py` (tokenize for Python, with ruff ERA001; a scan of the TMDL for DAX comments outside strings and for added measures without a `///` description); gitleaks for secret scanning; `checks/test_report_lint.py` (alongside `checks/fab-inspector-rules.json`) for Fair Play and accessibility basics — the built-in share counts every visual on the visible pages, requiring at least 75% built-in visuals and under half of each page's visuals and 1920 x 1080 area for custom visuals (the finished report uses 100% built-in visuals); `checks/test_contrast.py`; `checks/test_starter_unchanged.py`; `checks/test_regions.py`, `checks/test_page_text.py`, `checks/test_layers.py` and `checks/test_keyboard.py`; `checks/run_dax.ps1`, `checks/write_results.py`, `checks/recount.py` and `checks/test_recount.py` for end-to-end numeric verification; and `zizmor` for CI workflow checks. `pyproject.toml` and `uv.lock` declare the Python dependencies (pandas, DuckDB, Pillow, SciPy) and dev tools (pytest, ruff, zizmor).

## Data model

### Starter tables (never changed)

| Table | Grain and rows | Key fields used |
|---|---|---|
| `FactPlanet` | one planet, 6,470 | PlanetKey, PlanetName, StarKey, DiscoveryKey, DiscoveryYear, IsControversial, OrbitalPeriodDays, RadiusEarth (+Upper, +Lower), RadiusSource, SizeClass, SizeBasis, MassEarth, MassType, MassSource, Insolation (+Upper, +Lower), InsolationSource, HZStatus, HZPosition, HZCertainty, RockyCertainty, IsBaselineCandidate, CandidateConfidence, EarthSimilarity |
| `DimStar` | one star, 4,862 | StarKey, StarName, StarTempK, SpectralClass, DistanceLy, HZInnerFlux (hot edge), HZOuterFlux (cold edge), HZModelRange |
| `DimDiscovery` | one method, facility and telescope, 139 | DiscoveryKey, DiscoveryMethod, Facility |
| `DimYear` | one year, 35 | Year, Decade, Era (Early ground surveys to 2008, Kepler era 2009 to 2017, TESS era 2018 on) |
| `RefSolarSystem` | one Solar System planet, 8 | PlanetName, OrbitDistanceAU, RadiusEarth, OrbitalPeriodDays, Insolation, HZInnerFlux 1.107, HZOuterFlux 0.356, HZPosition, EarthSimilarity (Earth 1.000, Venus 0.778) |

Relationships: FactPlanet many-to-one to DimStar (StarKey), DimDiscovery (DiscoveryKey) and DimYear (DiscoveryYear to Year), single direction from the dimension, plus FactPlanet[SnapshotDate] to the hidden LocalDateTable that Desktop's auto date/time adds (every planet shares one snapshot date). The starter's tables carry no measures. `docs/data-audit.md` lists both from the TMDL. Lower error columns are stored negative, so every rule below takes their absolute value.

### Calculated columns

On `FactPlanet`. Every ranking column is blank outside the 21 baseline candidates, so no formula runs on the 6 rows whose recorded starlight range reaches 0 or below, the 19 with a range but no zone edges, or the 2 "Lower limit" radii.

| Column | Rule |
|---|---|
| `RadiusLo`, `RadiusHi` | RadiusEarth minus ABS(RadiusEarthLower), plus RadiusEarthUpper; blank when an error is missing |
| `StarlightLo`, `StarlightHi` | the same for Insolation; blank when an error is missing or given as 0 |
| `RadiusRangeKnown`, `StarlightRangeKnown` | TRUE when both bounds exist and differ from the value; RadiusSource "Estimated" is never known |
| `ChanceRocky` | split normal (0008 formula) P(R < 1.6) minus P(R < 0.5); blank when the range is unknown |
| `ChanceInZone` | P(S < RELATED(DimStar[HZInnerFlux])) minus P(S < RELATED(DimStar[HZOuterFlux])); blank when unknown |
| `ZonePosHot`, `ZonePosCold` | zone position of StarlightHi and StarlightLo: LN(S / inner) / LN(outer / inner), the scale of HZPosition (0 hot edge, 1 cold edge); blank when the range is unknown |
| `ActionTier` | first match wins: Hold (IsControversial), Measure size first (RadiusSource Estimated; 0005's "Measure its size first"), Re-measure first (ZonePosHot < 0, ZonePosCold > 1, radius range crosses 0.5 or 1.6, or a size or starlight error missing or given as 0), Observe now |
| `ActionTierOrder` | 1 Observe now, 2 Re-measure first, 3 Measure size first, 4 Hold |
| `TierReason` | every rule of the planet's tier that fires, joined with "and", for example Kepler-1652 b "Starlight range crosses the hot edge and radius range crosses 1.6" |
| `SettlingMeasurement` | Hold: "Confirmation it exists"; Measure size first: "Measured radius"; Re-measure first: each quantity whose range crosses or whose error is missing or given as 0 (Kepler-1652 b: "Starlight and radius"); Observe now: "None before observing" |
| `ShortlistRank` | 1 to 21 by ActionTierOrder, then EarthSimilarity descending, then PlanetName (ties at 0.897 and 0.845 fall in different tiers) |
| `ZoneFlag` | "◇" when RELATED(DimStar[HZModelRange]) is "Extrapolated" (the 3 TRAPPIST-1 planets), else blank |
| `RankedName` | ShortlistRank, PlanetName and ZoneFlag, for example "2  TRAPPIST-1 e ◇", for the table's first column |
| `Transits` | "yes" when RadiusSource is Measured, else "unknown" (0005's "not known"; the assumption is stated in Method notes) |
| `ZoneChanceBand` | very likely (0.9 or more), likely (0.67 to 0.9), about even (0.33 to 0.67), unlikely (below 0.33), error given as 0 (literal 0 error), error not recorded (blank error) |

The pages' columns hold for every planet, blank only where named:

| Column | Rule |
|---|---|
| `FlaggedName` | PlanetName and ZoneFlag, as RankedName without the rank, sorted by ShortlistRank; blank outside the 21 |
| `IsPlaced` | TRUE when HZPosition is not blank, so The Census can place the planet in its star's zone |
| `StarTypeBand`, `DistanceBand` | The Census's slices: Red dwarfs 2,300 to under 3,900 K, Orange dwarfs to under 5,300 K, Sun-like stars to under 6,000 K, Hotter stars 6,000 to 7,500 K; Within 50, 50 to 500 and Beyond 500 light years; blank when the value is missing or out of range |
| `ZoneSide`, `ZoneSideOrder` | Too hot (zone position under 0), In the zone (0 to 1), Too cold (over 1), Not placed |
| `FirstFail`, `FirstFailOrder` | where the planet first fails, size first then starlight: Too big, Too small, No size, Rocky too hot, Rocky too cold, Rocky no zone, Passes both |
| `MethodGroup`, `MethodGroupOrder` | Transit, Radial velocity, Other ways (microlensing, imaging and five other methods) |
| `CensusRadius` | distance from The Census's centre in chart units, the zone drawn 4 times wider: 208 + 24 x zone position below 0 (clamped at -8), 208 + 96 x zone position inside the zone, 304 + 24 x (zone position - 1) beyond it (clamped at 5); blank when the planet is not placed |
| `CensusAngleStar`, `CensusAngleDist` | degrees clockwise from 12 o'clock: four star-type slices of 90 degrees or three distance slices of 120, 2.5 degrees of padding at each divider, the angle inside a slice running with temperature or log distance (4 to 30,000 light years) |
| `CensusXStar`, `CensusYStar`, `CensusXDist`, `CensusYDist` | CensusRadius x SIN and x COS of the angle, on axes -420 to 420 with the star at 0, 0 |
| `SeatRowRadius` | The Shortlist's row by tier, in chart units from the protractor's centre: Observe now 286, Re-measure first 372, Measure size first 458, Hold 544; blank outside the 21 |
| `SeatTrueAngle`, `SeatAngle` | 180 x (1 - zone position), the hot edge at 180 on the left; SeatAngle spreads neighbours on a row (14 x RadiusEarth each + 5) chart units of arc apart, each crowded run keeping its mean angle; blank outside the 21 |

The Census's method bar and its queries (`census-found`, `census-zone-side-by-method`) use `FactPlanet[MethodGroup]`, labelled Transit, Radial velocity and Other ways and sorted by `FactPlanet[MethodGroupOrder]`. `DimDiscovery[MethodGroup]` (Transit, Radial velocity, Other methods) and its order column stay only for four measures from before 0010 (`Transit Share`, `Not Plotted Discoveries`, `Alt Discoveries`, `Alt Period Radius`); no visual uses them.

Verified benchmark values these columns reproduce (recounted in `docs/data-audit.md`): tiers Observe now 5 (Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, TRAPPIST-1 f, TRAPPIST-1 g), Re-measure first 6, Measure size first 7, Hold 3; rank 1 Kepler-1649 c; ChanceInZone Kepler-1649 c 0.918 (92%) and TOI-700 d 0.825 (83%, rounded once from the exact value); Kepler-62 f has no ChanceInZone.

### Calculated tables

The 0010 pages draw from these tables, each built in DAX from the starter tables and FactPlanet's columns ([0010](0010-orbits-redesign.md)):

| Table | Rows | Used for |
|---|---|---|
| `Arrangement` | Star type, Distance | The Census's button slicer; no relationship, so the Census measures read it with SELECTEDVALUE |
| `Slice` | the 4 star-type and 3 distance slices, each with its order, range text and start and end angles | The Census's slice bar |
| `SlicePlanet` | one row per planet per arrangement it has a slice in | the bridge from `Slice` to `FactPlanet`, both directions, so a click on a slice filters the planets |
| `DividerPoint` | 60 points per slice divider per arrangement, from radius 20 to 408 | The Census's dividers |
| `SunPlanet` | Venus, Earth and Mars from RefSolarSystem, placed on The Census in both arrangements and on The Shortlist's inner row (Earth and Mars) | the Sun's planets layer of each chart |
| `SeatPoint` | the 21, copied from FactPlanet with their row radius, seat angles and X and Y | The Shortlist's seats and the 21's layers; no relationship, so a drill through on FactPlanet[PlanetName] leaves every seat drawn |
| `SeatRange` | per seat, points along its own lane beside its row from ZonePosHot to ZonePosCold, about one each 10 chart units of arc and held inside the zone, with a stem from the seat to the lane; an open end where a range runs past a zone edge and on each side of Kepler-62 f, whose starlight error is given as 0; a true-place point joined to the seat along the row for each seat the spread moved further than its radius plus 4 (only Proxima Cen b). Columns `Lane`, `Part` (range, stem, end, true or join), `Point` and `Seq` | The Shortlist's ranges, open ends and true places |
| `SeatFlag` | 15 rows, one per planet and estimate or gap | The Shortlist's flag bar; filters `SeatPoint` both ways through PlanetName |
| `CircleOutline` | 1,441 outline points per Euler circle, the last on the first, each circle's and overlap's area true to its count | The method's circles |

Small lookup tables, each a DATATABLE with no relationship:

| Table | Rows |
|---|---|
| `FunnelStage` | All planets, Rocky-sized, Also in their zone, Also star 2,300 to 7,500 K |
| `Definitions` | the five rankings, named as on the pages ([0009](0009-redesign.md)): Action tiers (21); Tiers without disputed (18); Certainty flags, the organisers' flags with a measured radius (6: HZCertainty and RockyCertainty "Entirely" and RadiusSource Measured, which counts Kepler-62 f although its starlight error is given as 0); Flags without ◇, the same without TRAPPIST-1 (3); Earth Similarity alone (21) |
| `MissingReason` | Radius estimated from mass (9); Starlight error given as 0 (1); Mass only a minimum, M sin i (8); Mass estimated from radius (7); Mass only an upper limit (2: Kepler-62 f, LP 890-9 c); Zone edges extrapolated (3) |
| `RankBy` | One score alone, Measured sizes only, Certainty check: the rank-by steps the Shortlist measures read |

Measure homes, each with one hidden column: `_Measures` holds every measure but the page headers, and `_Census`, `_Shortlist` and `_ThreeTests` each hold their page's title, deck and header alt text.

The two tier definitions rank their planets by ShortlistRank. The other three rank by EarthSimilarity descending, and ties share a rank, so under Earth Similarity alone Kepler-1649 c and GJ 3378 b both rank 2. The matrix rows are the planets ranked 1 to 3 under at least one definition: Kepler-1649 c, TRAPPIST-1 e, Kepler-1229 b, Kepler-62 f, TOI-700 d and GJ 3378 b.

The funnel is nested and uses SizeClass and HZStatus, not RadiusEarth: 6,470 planets, 1,207 rocky-sized, 21 of those in their zone, 21 of those with a star in range. Dropped by reason: not rocky-sized 5,256, size unknown 7, too hot 1,103, too cold 3, zone unknown 80 (including KOI-55 b and c, whose star is out of range), star out of range 0; 6,449 dropped plus 21 kept make 6,470. The 188 in-zone planets of any size appear in the stage's label. This makes the funnel in [0002](0002-definition.md) nested so each stage is a subset of the one before.

### Measures, by display folder

Every measure has a description; none carries an inline comment (guardrails).

- Header (`_Census`, `_Shortlist`, `_ThreeTests`): `Census Title`, `Census Deck`, `Shortlist Title`, `Shortlist Deck`, `Three Tests Title`, `Three Tests Deck`, and in Alt text each page's `Alt Census Header`, `Alt Shortlist Header`, `Alt Three Tests Header`.
- Census: `Planets Found`, `Planets In Zone`, `Planets Both`, `Transit Share`, `Funnel Planets` (by FunnelStage), `Funnel Dropped Text`, `Census Headline` and its `Lead`, `Count` and `Tail`, `Census Story`, `Census Transit Story`, `Census Method Line`, `Not Plotted Period Radius` (disjoint: 353 with no period, 47 with no radius, 3 with neither, 403 in all), `Not Plotted Discoveries`.
- Shortlist: `Shortlist Headline` and its `Key`, `Lead` and `Tail`, `Shortlist Story`, `The Ask`, `Tier Symbol` (Observe now ◉, Re-measure first ●, Measure size first ◌, Hold ⊘), `Tier Count`, `Verdict Text`, `Zone Chance Text` (for example "likely, 83%" for TOI-700 d), `Size Range Text`, `Earth Similarity Shown`, `Light Years Shown`, `Rank Step`, `Step Rank`, `Rank Text`, `Shortlist Order`.
- Planet file: every measure reads one key and evaluates its attributes with REMOVEFILTERS(FactPlanet) and that key.
  - `File Planet Count`: baseline planets in the current filter context, from whichever column the hover or click filtered (PlanetName, FlaggedName or PlanetKey).
  - `File Planet Key`: the hovered or clicked seat's key when `SeatPoint` holds one planet, so the card on a seat shows that seat; else, when no ranked planet is in context and FactPlanet holds one planet, that planet's key, so a hover on The Census shows the hovered planet's own card; else the key of MIN(ShortlistRank) in the current context (MIN skips blanks), and rank 1 when `File Planet Count` is 0.
  - `File Title`, `File Verdict`, `File Reason`, `File Star Line` (star, class, temperature, distance, and "◇ zone edges extrapolated" when flagged), `File Size Text`, `File Chance Rocky Text`, `File Chance Zone Text`, `File Testable` ("The telescope can test it: yes, it transits" or "Unknown: no transit seen, size estimated from mass"), `File Settling`.
  - `File Size Bar` and `File Zone Bar`: SVG images 300 x 20 drawn only in role hexes. The rocky limits (0.5 to 1.6) or the zone (0 to 1) are a ghost fill between two ink ticks; the range is an ink bar over its part inside them, and a range that crosses a limit also draws its whole span as a thin ink line and an ink notch over each limit it crosses; Earth is an ink ring on the size bar; an estimated size is a grey dot and an unknown starlight range a grey hollow ring. Drawn strictly in the ink, grey and ghost roles from `theme/roles.json`.
- Certainty and missing data: `Zone Pos`, `Zone Pos Hot`, `Zone Pos Cold`, `Zone Label`, `Range Label Zone`, `Radius Shown`, `Radius Lo Shown`, `Radius Hi Shown`, `Missing Count` (by MissingReason), `Missing Line`.
- Method: `Definition Rank`, `Rank Under Definition` (by Definitions; "out" when excluded), `Top Pick`, `Definition Text`, `Assumptions Text`, `Evidence Pick`, `Evidence Headline`, `Evidence Headline Rest`, `Evidence Story`.
- Theme: `Data Line` writes the data line from the snapshot date. No measure returns a colour: every drawn colour is a role hex from `theme/roles.json`, in the PBIR or in the card bars' SVG, and the hex lint reads the TMDL as well as the PBIR. `Colour Accent`, `Colour Warning`, `Colour Band Accent`, `Row Colour`, `Alt Palette Switch` and the `Palette` table went with 0009's colour-blind switch.
- Alt text: one `Alt <visual>` per visible visual that is not decorative, each stating that visual's finding, with live numbers on data visuals.
- Subtitles: none. Every chart's title and subtitle are off and no `Subtitle <visual>` measure exists; what a chart leaves out is said once on its page by a measure-driven note, such as `Not Placed Note` under The Census's slice bar.

## Pages

Record [0010](0010-orbits-redesign.md), accepted on 10 Dec 2026, sets these pages; it replaces 0009's page plan, theme and colour-blind switch. The report has three reachable pages and one hidden tooltip page, and no bookmarks. Each page answers its own question at its own level: The Census covers all 6,470 planets, where they sit and how they were found; The Shortlist covers only the 21, ranked, with how sure each placing is; The method is the one place that shows how 6,470 become 21. A fourth page, Crossing, was dropped on 10 Dec before it was built, because it repeated the others: its region counts are on The method and its estimated-or-missing bar is on The Shortlist.

| Tab | Page | Question it answers |
|---|---|---|
| 1 | The Census | what is out there, where it sits and how it was found (all 6,470) |
| 2 | The Shortlist | the 21 ranked, how sure each is, what to observe first |
| 3 | The method | what Earth-like means, how 6,470 become 21, and how top picks hold up across five rankings |
| hidden | Planet card (tooltip) | one planet's numbers on hover over a stack's hit layer or table: the full card for the 21, a short card for every other planet on The Census |

The brief's read-me names page 1 The Census and page 2 The Shortlist, so those tab names and that order are fixed.

### Images

Static drawings behind the data, never data. No image carries text, numbers or planets; every label is Power BI text. A background PNG may hold leader lines (lines only). The ring and ink circle are static raster backdrops registered in `report/SecondEarth.Report/StaticResources/RegisteredResources/`.

| Object | Page | Registered resource |
|---|---|---|
| Green gouache ring | The Census | `census-ring.png` |
| Ink circle texture | The method | `three-tests-ink-circle.png` |

### Folders and image names

Each page's PBIR folder under `report/SecondEarth.Report/definition/pages/`, the registry file name its checks use under `checks/numbers/`, `checks/decorative/`, `checks/static_text/`, `checks/keyboard/` and `checks/regions/`, its recount module, and the image names `report.json` registers.

| Page | Folder | Registry file | Recount module | Images |
|---|---|---|---|---|
| The Census | `e2a0c3n5u5s0000p0001` | `census.json` | `checks/recount_census.py` | `census-ring.png` |
| The Shortlist | `e2a0s4o7r3t0000p0002` | `shortlist.json` | `checks/recount_shortlist.py` | none |
| The method | `e2a0t3h7t5s0000p0003` | `three_tests.json` | `checks/recount_three_tests.py` | `three-tests-ink-circle.png` |
| Planet card (hidden) | `e2a0p1l4n3t0000p0005` | `planet_card.json` (numbers only) | `checks/recount.py` | none |

Entries no page owns sit in `checks/numbers/report.json` (the page navigator's alt text), `data.json` (the audit, sanity and candidate data) and `delivery.json`. `delivery.json` still exports eleven texts from measures written before 0010: `evidence-band` and `method-alt-text`, which the README's rankings point pins, `shortlist-table`, which `checks/test_planet_file.py` reads, and eight that no doc or test reads any more (`census-transit-story`, `census-alt-text`, `census-dropped`, `census-not-plotted`, `shortlist-headline`, `shortlist-alt-text`, `missing-line`, `definition-text`). They stay registered while their measures stay in the model.

### Rules on every page

- 1920 x 1080, opaque `#F5F5F5` (`paper`) canvas (Planet card stays opaque `#FFFFFF`) under a borderless `#FFFFFF` masthead with a 1 px `#E0E0E0` bottom hairline; `#FFFFFF` cards with 1 px `#E0E0E0` borders and subtle `#111111` drop shadows paired with one `#111111` (`ink`) dark anchor card per page (`6,470` hero on The Census, selected seat dossier on The Shortlist, `21` hero on The method); uniform 12 px corner radius on every card, 12 px outer gaps between stacked and adjacent cards, and at least 16 px inner padding on all four sides (18–20 px left/right, 16+ px top/bottom).
- Header: a sentence title with its number (34 pt Segoe UI Semibold), a grey deck (18 pt), and the page navigator top right with the three tab names. The navigator's buttons are pills: `shape.tileShape` 'pill', which Desktop kept in a probe save (its other values, read from Desktop's own navigator script, are rectangle, rectangleRounded and rectangleRoundedByPixel), with the label's top margin 0 and bottom margin 8 so the words sit in the middle of the pill. The lint fails a navigator with any other shape.
- Footer: the page's formula on the left, "NASA Exoplanet Archive, 15 Nov 2026. Zone edges: Kopparapu et al. 2014." on the right (13 pt grey).
- Nothing under 12 pt, and every card tall enough for its text. Segoe UI's line box is 1.33 em with the baseline 1.079 em down; g, j and y reach 0.235 em below it and d and l 0.740 em above. A card row centred in its box needs 1.298 em, one aligned to the top 1.314 em and one aligned to the bottom 0.991 em, plus a whole line box for a label under the value. The Census's panel heading (22 pt) is 40 px and its slice names (16 pt) 30 px for that reason: at 34 and 26 px they cut off the tails of p, g and y.
- At most seven named regions per page, each with a bounding box in the Regions section below. Every visual sits inside exactly one region. The header is one region; the footer is not counted. The element test checks regions, not text boxes.
- One hero number per page, and each page's hero is a different number: 6,470 on The Census, 5 on The Shortlist, 21 on The method.
- Direct labels. Earth is the reference on every page.
- No first person, meta commentary, or statistical jargon. Odds go in words with the number ("very likely, 92%", or ">99%" where a chance rounds to 100%).
- No two pages open on the same planet, the same panel or the same chart encoding: The Census panel opens on the whole population, The Shortlist panel on rank 1, and The method has no planet panel.
- Built-in visuals only: scatter, bar, table, card, text box, button, button slicer, page navigator, image. No Deneb, no custom visuals.
- No bookmarks: bookmark views count toward the page limit, and the lint fails a bookmarks folder.
- One hidden tooltip page, the Planet card, slimmed and bound to four visuals: The Census's hit layer, The Shortlist's ranked table and trade-off scatter, and The method's sensitivity matrix. Every other visual that can show a tooltip has it switched off, cards and slicers included, because Desktop shows its default tooltip, with the model's own measure names, wherever the setting is missing; text boxes, buttons, shapes and the navigator show none. On The Shortlist the ranked table and trade-off scatter show the 21 (`SeatPoint`). On The Census the hit layer holds every placed planet, so the card shows the full card for the 21 and a short card for every other planet (its name, star, distance and the first test it fails, `FirstFail`, then how and when it was found, its size, its starlight and where it sits against its star's zone, in role colours), and never falls back to rank 1.
- No reader ever sees a drawing coordinate: X and Y measures are named by meaning, and Show as table lists meaningful columns.
- Every visual has an alt-text measure under 250 characters that states its finding, and a tab-order position in reading order. Decorative layers sit out of tab order in the page's decorative list.
- Every number shown is registered with a DAX query and a recount, per page.
- Band edges: star temperature [2,300, 3,900), [3,900, 5,300), [5,300, 6,000), [6,000, 7,500] K, which the method section says (two shortlisted hosts catalogued as class K sit with red dwarfs, and 161 placed planets do on The Census); distance under 50, 50 to under 500, 500 and over, in light years; method Transit, Radial velocity, Other ways (microlensing 294, imaging 98 and 74 by five other methods).

### Mechanisms every page uses

Each visual mechanism below was validated in Power BI Desktop before being applied consistently across the three pages:

1. Scatter over an image. Title, subtitle, axes, legend, border, background and shadow off; padding 0; `bubbles.preventOverflow` (Auto-fit markers) false; `general.responsive` false; `general.dataVolume` 10000 and high-density sampling off on every layer; explicit start and end on both axes. The background is a PNG with alpha whose extent matches the axis range, set as the plot-area image with fit "Stretch", so it stretches with the data and needs no page-pixel calibration. Fit "Fill" crops the image, because the plot area starts 8 px below the visual's top edge; calibration with "Stretch" put the axis corners within 0.71 px and the ring's inner edge within 0.38 px of their marks. Property names follow Power BI Desktop's own PBIR schema rather than hand-guessed keys. Calibration verified four marker points at the axis corners and one on the ring's inner edge, each within 2 px of the backdrop's mark, plus a post-click check confirming every in-plot label stays drawn (Desktop raises a clicked visual over the others). In-plot labels therefore sit off points: Desktop draws a clicked layer over text boxes, so a label over points loses pixels after a click, while a label over empty plot space stays whole. Where a label belongs inside a dense area (The Census's "too hot" in the inner disc), it sits in the nearest empty space with a leader drawn into the background; no text goes into an image, and every label stays Power BI text.
2. Layers instead of cross-highlight. Desktop 2.160 applies a bar click to a scatter as a filter, not a dim. The Census's orbit chart is a stack of scatters in one box, bottom to top: a ghost of all points (NoFilter from every control and click, decorative); the plotted points (filtered by the controls and by a click on the hit layer); the 21; the Sun's planets; a ring layer whose X and Y are blank unless one planet is selected (blank by default on The Census); and on top a hit layer, the plotted layer's points again at the plotted size with markers and borders fully transparent and the Planet card as its tooltip, at z 6000. Desktop gives every click and hover anywhere in a stack's box to its topmost visual, so a ring on top would capture clicks while the plotted layer on top would hide the ring under its points in dense areas. On The Census the hit layer (`c3n5u5s00000000v0009`) is transparent, holds every placed planet, sits on top, is out of tab order and is in the decorative list; the 21's layer (`c3n5u5s00000000v0008`) carries the page's tab stop and alt text for the chart. A click on the hit layer selects one planet and DataFilters the plotted layers, the 21's outline layer, the ring and the panel, while the ghost stays whole (NoFilter): the rest of the cloud then reads as the ghost for a clean dim effect, and the ring is drawn round the clicked planet over every layer. The bars DataFilter the hit layer as they filter the plotted layer, so after a method click the hit layer holds only that method's planets; a plain click on a planet drops the method and Ctrl+click keeps it. The hit layer's click leaves the bars and the ghost unfiltered, and a click on its empty area clears every selection. Verified in Power BI Desktop: a click in the densest cloud leaves 1 plotted point with the ring on it (both unfiltered and under a method filter such as Radial velocity), while the ghost keeps all 5,790 points in place. The Planet card opens over every point of the hit layer and names the hovered planet (`File Planet Key` reads the hovered candidate, then the one hovered planet, and only then the best rank): the full card for the 21, a short card (name, first failing test, star line and four facts) for every other planet, never rank 1. X and Y come from columns (or measures reading the row), never from a measure wrapped in ALL. Each layer has an unsampled-count test in `checks/test_layers.py`.
3. Drill through. FactPlanet[PlanetName] (6,470 distinct values) is the identity on The Census and The method, and the drill field into The Shortlist. The Shortlist's ranked table, trade-off scatter, flag bar and their counts sit on the disconnected `SeatPoint` table (the 21), so a drill never thins them. The Shortlist dossier panel reads SELECTEDVALUE(SeatPoint[PlanetName]), then the drill value, then rank 1. "Keep all filters" is off; the automatic back button is deleted (the navigator is the way back). The page-set lint allows a Drillthrough binding on The Shortlist only, with its type key only, and fails any other binding or page, with a planted case for each. A route button's destination is blank when it does not apply, with an empty disabled style; it stays in tab order and its alt text says why.
4. Buttons and hotspots. No button or text box lies over points. A clickable large number or multi-line label is a card or text box with a blank button over it, placed where no points fall. Desktop raises a clicked visual over everything in its box, so where a route has to sit inside a chart's box (The method's zone and star cards lie inside the star circle), transparent decorative shapes tile the rest of the box and take any click there, so every route keeps working after a chart click. In Desktop's editing view buttons need Ctrl+click (the README, the write-up and the button tooltips say "Ctrl+click in Power BI Desktop"); slicers and chart clicks take a plain click.
5. Marker sizes. Fixed sizes on The Census. On The Shortlist's trade-off scatter, marker size pairs with fill colour by action tier (`Scatter Tier Size`: Observe now large, Re-measure first and Measure size first medium, Hold small) as a second non-colour cue alongside the direct subtitle key.

### Routes between pages

| From | Click | Goes to |
|---|---|---|
| every page | page navigator, top right (keyboard reachable) | any page |
| The Census | the hero "6,470" | The method (how 6,470 become 21) |
| The Census | "See its rank" in the planet panel (blank outside the 21) | The Shortlist on that planet |
| The Shortlist | the definition line | The method |
| The method | "In the habitable zone 188" or "Star 2,300 to 7,500 K 6,108" | The Census |
| The method | a planet in the sensitivity matrix, then "See its rank" | The Shortlist on that planet (the keyboard route to a candidate) |

Outgoing routes, hover tooltips, in-plot label survival after chart clicks, and full keyboard navigation (tabbing through each page and walking every table registered in `checks/keyboard/<page>.json`) are verified end to end in Power BI Desktop and enforced structurally by `checks/test_report_lint.py` and `checks/test_keyboard.py`.

### The Census (Orbits)

The page draws every placed planet around its own star. Distance from the centre is the planet's place in its own star's habitable zone; the slice is its star's type, or its distance band. A method click shows where each way of finding planets reaches. The plot circle (r = 413) is filled with `ink` (`#111111`) and rimmed with `charcoal` (`#262626`, 1.5 px) on the `#F5F5F5` (`paper`) canvas so it reads as looking down on orbits in dark space around a bright white (`#FFFFFF`) centre star (9 px disc with a short halo and spikes). The opaque-interior green gouache ring (`band:ring`, `#2E7D4B`, composited >= 3:1 against `#111111`) marks the habitable zone (r = 208 to r = 304), light `ghost` (`#D6D6D6`) reference rings trace Venus's, Earth's and Mars's orbits (−0.48, 0.09 and 0.83) over fine `context dot` (`#949494`) spacing rings, the 21 rocky-sized in-zone planets are the brightest solid white discs, and the right-hand statistics sit in one `#111111` (`ink`) dark anchor hero card above three `#FFFFFF` framed cards (1 px `#E0E0E0` border, 12 px corner radius, 12 px outer gaps).

- Title, a measure on the arrangement: Star type "5,248 of 5,790 placed planets orbit too close to their star for liquid water"; Distance "3,826 of 5,775 placed planets lie more than 500 light years away". Deck (18 words): "Green band: habitable zone. White rings: Venus, Earth, Mars orbits. White discs: 21 rocky in-zone (0.32% of 6,470)." Footer, two lines: "From the star: zone position = log(S_in / S) ÷ log(S_in / S_out), S = starlight; the zone is drawn 4 × wider." and "Slices are equal, so dot density shows how many planets each holds."
- Radius, piecewise with the zone drawn 4x wider, for zone position h: r = 208 + 24h below 0 (clamped at -8), 208 + 96h inside the zone, 304 + 24(h - 1) beyond it (clamped at 5); the axis range is ±420.
- Angle, equal slices: by star type four of 90°, clockwise from 12 o'clock, cool to hot; by distance three of 120°, near to far; 2.5° of padding on each side of a divider, never more than a quarter of a slice. Inside a slice the angle runs with star temperature or log distance; planets of one star share a ray.
- Arrange by: a button slicer on `Arrangement` left of the chart's box at its top (single select, forced, default Star type), outside the box because Desktop raises a clicked scatter over every visual in its box. X and Y measures pick the arrangement's columns with SWITCH; the dividers are one scatter with FactPlanet[PlanetKey] as its one Details field, 60 keys per ray (key - 1 = ray × 60 + step), reading `DividerPoint` for the slice dividers and adding the leaders to the Sun's planets: 420 points by star type (120 of them the leaders), 240 by distance, one grey fill and no Series. Dividers and leaders are points of that scatter, not part of the background, so the ring is the one background for both arrangements. Both arrangements are included.
- Layers: a dark-grey ghost of the placed planets (`#5C5C5C` at 45% transparency on `ink`); slice dividers and Sun leaders (`#949494` opaque, 3.03:1 on white and 6.22:1 on `ink`); context dots (`#949494`, 6.22:1 on `ink`); in-zone planets that are not rocky-sized, dark circles with a 1.5 px `#D6D6D6` border (3.73:1 ink fill and 3.48:1 light border on `band:ring`); the 21, solid white discs with a 2 px ink outline (5.06:1 on `band:ring`), all at one fixed size, over dimmed hollow outlines (`#111111` fill, `#949494` border) when filtered; a white selection ring layer, blank until a planet is clicked; Venus, Earth and Mars as dark-centred hollow white rings on the Sun's ray (5,772 K, lower left), labelled at the left with leaders drawn by the divider scatter, and in Distance on the 12 o'clock ray at 0 light years with one label.
- In-plot labels only where no points fall: "star" (`#D6D6D6`) and "too hot" (`#FFFFFF`, 18.88:1 on `ink`) inside the dark circle, "too cold" (`#5C5C5C`, outside `DARK_RADIUS = 413` on `#F5F5F5`) and "habitable zone" (`#115C2D`, `green dark`, 7.43:1 on `#F5F5F5`), and each slice's name (`#111111`) and range (`#5C5C5C`) outside the circle on `#F5F5F5`.
- Right column:
  - Hero card (`#111111` dark anchor card): "6,470" in `#FFFFFF`, "planets found around other stars since 1992" in `#D6D6D6`, with a blank button over it to The method, paired with the "Discoveries per year" column chart (`c3n5u5s00000000v0060`) marking the Kepler (2009) and TESS (2018) launches.
  - "How they were found", a bar on FactPlanet[MethodGroup] inside a `#FFFFFF` framed card: Transit 4,799, Radial velocity 1,205, Other ways 466, in `#262626` (`charcoal`), with a measure-driven transit-bias note below it. A click filters the plotted layers and the slice bar; the ghost stays. Interactions to the hero: None.
  - "Share in the habitable zone", one row per slice of the current arrangement inside a `#FFFFFF` framed card: `Slice Rest` is `#E0E0E0` (`hairline`) with a 1 px `#5C5C5C` (`grey`) border, `Slice In Zone` is `#1A8040` (`habitable green`), labels "45 of 560". A click filters the plotted layers and the method bar. Under it, by arrangement: "680 can't be placed: no starlight or zone edges recorded" or "695 not drawn: 680 can't be placed, 15 no distance".
  - Panel, one card inside a `#FFFFFF` framed card with the row words (`#5C5C5C`) inside the values (`#111111`) and card labels off, showing the current selection. Its counts follow the planets each arrangement draws, so by distance it reads "All 5,775 placed"; a slice and a method together read "<slice>, <method>", with "ly" for a distance slice so the heading fits. Nothing selected: "All 5,790 placed": Too hot 5,248, 4,511 of them by transit (86%); In the zone 188, 140 of them by radial velocity; Too cold 354. A method: "Found by radial velocity": Too hot 716; In the zone 140 of the 188, the most of any method; Too cold 305 (Transit and Other ways the same rows). A slice: "Sun-like stars, 2,434 placed": too hot, in the zone and too cold; where none in the zone is rocky-sized, the reason and the nearest miss with its size range ("77 in the zone: 72 too big, 5 with no radius recorded" and "Kepler-452 b 1.63 × Earth (1.43 to 1.86), across the 1.6 limit; 1,799 light years away"). A planet: Found (method, year), Star (type, temperature), Distance, Place ("too hot", "inside its star's habitable zone", "too cold"); "See its rank" (`#115C2D`, `green dark`) for the 21, with a blank destination for the rest. Size, starlight and certainty are left to The Shortlist.
- Interactions: scatter to the hero and both bars None.
- Rendering choices: Power BI scatter layers have no multiply blend, so in-zone dots sit over the ring with an ink fill and light border; labels use one colour without white text halos.

### The Shortlist

Only the 21: ranked, how sure each placing is, and what to observe first.

- Title "5 of the 21 are ready to observe now, Kepler-1649 c first". Deck "Ranked by action tier, then Earth similarity; certainty ranges and missing data set what to observe first." Definition line, a text box with a blank button over it to The method: "Earth-like here: 0.5 to 1.6 × Earth's size, starlight between its own star's two zone edges (Kopparapu 2014), star 2,300 to 7,500 K."
- Ranked table (`22a00000000000000007`) on `SeatPoint`: all 21 candidates with zero scrollbars, nine columns (`#`, `Planet`, `Tier` with symbol and words in accessible tier text colours, `Similarity`, `Size range`, `Zone pos.`, `Zone chance`, `Light years`, and `Star` by temperature band matching The Census and dossier), opening the Planet card on hover.
- Trade-off scatter (`22a00000000000000010`) on `SeatPoint`: Earth similarity against log distance (3 to 1,500 ly, y-axis on the right for Venus label clearance), opaque Venus 0.778 reference line, tier fill colour plus tier marker size (`Scatter Tier Size`) as a non-colour cue, subtitle noting the nearest 9 estimated sizes and size key, opening the Planet card on hover.
- "What is estimated or missing for the 21" (`22a00000000000000030`), a built-in bar on `SeatFlag` in `#262626` (`charcoal`) inside a `#FFFFFF` framed card under the scatter: 9 sizes estimated (8 from a minimum mass, so they may be larger); 2 masses are upper limits; 3 zones extrapolated (`◇`); 1 starlight error given as 0. Clicking a row filters the table, scatter and dossier.
- Dossier panel inside the `#111111` (`ink`) dark anchor card: text box (`22a00000000000000040`: rank `#5CD68D`, planet name and body lines `#FFFFFF`, optional range note `#D6D6D6`) beside Earth comparison bars (`22a00000000000000041`: `#949494` `bar grey` with white whiskers, `#5CD68D` Earth reference line at 1, and an overlapped invisible anchor bar at 1.88 placing every white two-decimal value label clear of whiskers and the Earth line for all 21 candidates). Shows "Rank 1 Kepler-1649 c" by default, or any clicked/drilled candidate.
- "The ask" recommendation bar (`22a00000000000000045`) in a full-width `#FFFFFF` framed card at the foot of the page.

### The method

What Earth-like means, how 6,470 planets narrow to 21, how top picks hold up across five rankings, and where their starlight ranges sit across the habitable zone.

- Title "Three tests narrow 6,470 planets to 21". Deck "Each circle holds the planets that pass one test; its area is their number".
- An area-true Euler diagram (`3e57c1c1e5000000a001`): star 6,108, rocky 1,207, zone 188, overlap 21. All three Euler circles (`Star`, `Rocky`, `Zone`) are filled with `#FFFFFF` (`canvas`) with `#111111` ink borders, and the 21-planet Rocky ∩ Zone overlap is painted in `#1A8040` (`habitable green`) over `three-tests-ink-circle.png`. Every count is a measure-driven card; "In the habitable zone 188" and "Star 2,300 to 7,500 K 6,108" route to The Census.
- Where the rest fail, two measure-driven region labels in `#5C5C5C` (`grey`) with leaders: outside the rocky circle "5,263 fail on size: 5,205 too big, 8 too small, 50 with no radius"; in the rocky circle outside the zone circle "1,186 rocky-sized fail zone test: 1,103 too hot, 3 too cold, 80 unknown".
- Sensitivity matrix (`3e57c1c1e5000000a014`) raised inside a `#FFFFFF` framed card (`1100, 164, 724, 420`): six top picks across five plainly named rankings (`Action tiers`, `Tiers, confirmed only`, `Catalogue flags, measured`, `Same, not extrapolated`, `Earth Similarity alone`), highlighting rank 1 with a filled dot and habitable green text, opening the Planet card on hover, and driving "See its rank" (`3e57c1c1e5000000a017` / `3e57c1c1e5000000a018`, at `1656, 536, 150, 32`) to drill through to The Shortlist.
- Starlight zone strip (`3e57c1c1e5000000a019`) inside a `#FFFFFF` framed card (`3e57c1c1e5000000c011`) below the sensitivity matrix (`1100, 596, 724, 402`): a horizontal `clusteredBarChart` plotting the six top picks' zone-position uncertainty ranges (with explicit error bars, central markers, `#1A8040` habitable green for inside-zone ranges and `#111111` ink for edge-crossing ranges, plus `error given as 0` in words beside Kepler-62 f) against labelled `Hot edge` (`0`), `Earth` (`0.0896`), `Mars` (`0.8323`) and `Cold edge` (`1`) reference lines, showing how a range crossing the hot edge keeps TOI-700 d out of Observe now despite leading on Earth Similarity alone.
- Hero inside a `#111111` (`ink`) dark anchor card: "21" in `#5CD68D` (`green light`), "pass all three tests, as Earth does" in `#FFFFFF` (`canvas`). Notes inside a `#FFFFFF` framed card in `#5C5C5C` (`grey`): "349 pass none on the data recorded; 298 of them have no star temperature." "13 rocky planets fail the star test: 11 have no star temperature recorded, 2 orbit a 27,730 K star." "Zone edges exist only for 2,300 to 7,500 K stars."
- Footer: the three tests in one line, then "Left counts test size first, then starlight."

### Numbers

Verified by `checks/recount.py` against the starter CSVs.

Discoveries: 6,470 planets, found from 1992 to 2026: 4,799 by transit (from 2002), 1,205 by radial velocity (from 1995), and 466 other ways.

Placing: 5,790 placed. 680 are not: 596 lack starlight, 43 record zero starlight with valid zone edges, and 41 have starlight but no zone edges (39 outside 2,300 to 7,500 K and 2 with no star temperature). 15 placed planets have no distance, so 5,775 are placed with a distance.

Zone side of the 5,790 placed:

| Group | Placed | Too hot | In the zone | Too cold | Rocky-sized in the zone |
|---|---|---|---|---|---|
| All | 5,790 | 5,248 | 188 | 354 | 21 |
| Transit | 4,571 | 4,511 | 47 | 13 | |
| Radial velocity | 1,161 | 716 | 140 | 305 | |
| Other ways | 58 | 21 | 1 | 36 | |
| Red dwarfs | 560 | 468 | 45 | 47 | 19 |
| Orange dwarfs | 1,689 | 1,545 | 50 | 94 | 2 |
| Sun-like stars | 2,434 | 2,195 | 77 | 162 | 0 (72 too big, 5 no radius) |
| Hotter stars | 1,107 | 1,040 | 16 | 51 | 0 |
| Within 50 light years | 218 | 134 | 37 | 47 | 12 |
| 50 to 500 light years | 1,731 | 1,350 | 108 | 273 | 4 |
| Beyond 500 light years | 3,826 | 3,749 | 43 | 34 | 5 |

Radial velocity planets placed by distance: 186 of the 218 within 50 light years, 854 of the 1,731 at 50 to 500 light years, and 121 of the 3,826 beyond 500. Transit found 3,682 of the 3,826 placed planets beyond 500 light years.

First fail (size first, then starlight; it sums to 6,470): too big 5,205, too small 8, no radius 50, rocky too hot 1,103, rocky too cold 3, rocky unknown zone 80, passes both 21. So 5,263 fail the size test, and 1,186 of the 1,207 rocky-sized fail the zone test.

Three tests: star 6,108, rocky 1,207, zone 188, all three 21, none 349 (298 of them have no star temperature). 13 rocky planets fail the star test: 11 have no star temperature recorded, and 2 (KOI-55 b and c) orbit a 27,730 K star. Zone edges exist only for 2,300 to 7,500 K stars.

Tiers: Observe now 5, Re-measure first 6, Measure size first 7, Hold 3.

Estimated or missing for the 21: 9 sizes are estimated, 8 of them from a minimum mass, so they may be larger; 2 masses are upper limits (Kepler-62 f, LP 890-9 c); zone edges are extrapolated for TRAPPIST-1 e, f and g (the star is 2,566 K, below the model's range); 1 starlight error is given as 0 (Kepler-62 f).

Reference values: zone positions Earth 0.09, Venus -0.48, Mars 0.83; Kepler-452 b 1.63 × Earth (1.43 to 1.86), 5,757 K, 1,799 light years; Proxima Cen b found by radial velocity in 2016, star 2,900 K, 4.2 light years, inside its star's zone.

### Regions

Each page's named regions and bounding boxes (x, y, w, h at 1920 x 1080), at most seven counted regions per page, with the header counted as one and the footer not counted. `checks/regions/<page>.json` holds the same boxes, and `checks/test_regions.py` fails an eighth counted region, two regions that overlap without one holding the other, and any visual outside every region. A region may hold another (The method's `seat` region sits inside its `matrix` region); a visual belongs to the innermost region that holds it.

Every page shares the header (0, 0, 1920, 160), which holds the shared borderless `#FFFFFF` masthead bar, 1 px `#E0E0E0` bottom hairline, title, deck and navigator, and the uncounted footer (96, 1000, 1728, 64) with its 1 px `#E0E0E0` hairline divider.

| Page | Region | Box | Holds |
|---|---|---|---|
| The Census | ring | 96, 176, 1144, 824 | the arrange-by slicer, the ring chart and its layers, the in-plot labels |
| The Census | hero | 1288, 172, 536, 160 | the `#111111` dark anchor hero card, "6,470" and its line, "Discoveries per year", and the button to The method |
| The Census | methods | 1288, 344, 536, 192 | the `#FFFFFF` framed methods card, "How they were found" and the transit-bias note |
| The Census | zones | 1288, 548, 536, 240 | the `#FFFFFF` framed zones card, "Share in the habitable zone" and the line under it |
| The Census | panel | 1288, 800, 536, 196 | the `#FFFFFF` framed panel card, selection panel and "See its rank" |
| The Shortlist | definition line | 96, 166, 1728, 30 | the definition line and its button to The method |
| The Shortlist | ranked table | 96, 204, 1084, 720 | the `#FFFFFF` framed 21-row ranked table card |
| The Shortlist | tradeoff scatter | 1192, 204, 632, 276 | the `#FFFFFF` framed similarity-against-distance scatter card |
| The Shortlist | data gaps | 1192, 492, 632, 220 | the `#FFFFFF` framed card and "What is estimated or missing for the 21" bar |
| The Shortlist | planet dossier | 1192, 724, 632, 200 | the `#111111` dark anchor dossier card and Earth comparison bars |
| The Shortlist | the ask | 96, 936, 1728, 56 | the full-width `#FFFFFF` framed recommendation bar |
| The method | circles | 96, 166, 880, 704 | the Euler diagram, its count cards, buttons and region labels |
| The method | matrix | 1100, 164, 724, 420 | the `#FFFFFF` framed sensitivity card (`3e57c1c1e5000000c010`) and "Top picks across five rankings" matrix (`3e57c1c1e5000000a014`) |
| The method | seat | 1656, 536, 150, 32 | the seat label (`3e57c1c1e5000000a017`) and "See its rank" drillthrough button (`3e57c1c1e5000000a018`), inside the matrix region |
| The method | zone strip | 1100, 596, 724, 402 | the `#FFFFFF` framed card (`3e57c1c1e5000000c011`) and horizontal starlight zone strip (`3e57c1c1e5000000a019`) |
| The method | hero | 96, 878, 344, 122 | the `#111111` dark anchor hero card and "21 pass all three tests, as Earth does" |
| The method | notes | 452, 878, 524, 122 | the `#FFFFFF` framed notes card and the three notes |

### Tooltip page

Planet card, hidden, 720 x 332, bound to The Census's hit layer (every placed planet), The Shortlist's ranked table and trade-off scatter (the 21), and The method's sensitivity matrix. The page fits the full card with no empty band: 720 px wide so the longest tier line and star line (TRAPPIST-1's, with "◇ zone edges extrapolated") stay on one line each, and the size and zone tables share one 580 px column grid, so their bars and rules line up. For one of the 21 it shows the planet, its tier and reason, its size with its range against 0.5 to 1.6 with Earth marked, its zone position with the edges, the chance it is in the zone in words with the number, light years, and what would settle it. For any other planet it shows the short card: the name, the first test it fails (`File First Fail`, from FirstFail) and its star line, with the verdict, size, zone and settling rows blank, then four facts in a two-by-two grid of measure-bound text boxes in the space those rows leave: Found (`File Short Found`: method and year), Size (`File Short Size`: radius in Earth radii, at least for a lower limit, estimated from mass where it is, or no radius recorded), Starlight (`File Short Starlight`: times Earth's, or no starlight recorded) and Habitable zone (`File Short Zone`: too hot, in, too cold, or not placed when HZPosition is blank). Their words and values are blank for the 21, so the full card is unchanged, and the planet-card-short-facts export lists every text each of them shows over all 6,470 planets. The tables' headers are drawn in white and their header words are measure-bound text boxes over them, because Desktop has no switch to hide a table's headers and the short card must show none. No drawing coordinate appears on it.

### Theme tokens

`theme/roles.json` holds these 12 roles and the 43 drawn pairs to check; the Power BI theme and every hex in PBIR and TMDL use only them. Ratios are against `canvas` (`#FFFFFF`) unless named: text needs 4.5:1 and chart marks 3:1, against `canvas`, `paper`, `ink`, and each backdrop's sampled band colour (`band:ring`, `band:protractor`, `band:ink_circle`). One restrained green, black and white palette, safe through luminance, shape and size as well as hue; no colour-blind switch. `checks/test_contrast.py` computes every role against every ground: a pair that is drawn is in `pairs` and meets its minimum, a pair never drawn is in `exempt` with its reason, and a pair in neither fails.

| Role | Hex | Used for | Ratio |
|---|---|---|---|
| canvas | #FFFFFF | card surfaces, masthead, protractor face, Euler circles, Planet card, bright text and discs on dark | 18.88:1 on `ink`; 5.06:1 on `band:ring` |
| paper | #F5F5F5 | opaque visible-page canvas and subtle hover pill fill | ground (17.32:1 `ink`, 6.13:1 `grey`, 4.58:1 `habitable green`, 7.43:1 `green dark`) |
| hairline | #E0E0E0 | 1 px card borders, masthead and footer rules, inactive pill outlines, Census non-zone `Slice Rest` fill (bordered in `grey`) | decorative / bordered fill (exempt) |
| ghost | #D6D6D6 | Shortlist dimmed ghost, Planet card SVG, light muted text on `ink` | 12.99:1 on `ink`; 3.48:1 on `band:ring` |
| context dot | #949494 | Census placed planets and spacing rings on dark disc, Shortlist Hold markers and reference dots; marks only | 3.03:1 on `canvas`; 6.22:1 on `ink` |
| bar grey | #949494 | Shortlist Earth comparison bars inside the dark seat dossier (`ink` InsideBase labels 6.22:1) | 3.03:1 on `canvas`; 6.22:1 with `ink` |
| grey | #5C5C5C | decks, secondary labels, notes, footers, "too cold", "hot edge", "cold edge", `Slice Rest` border | 6.69:1 on `canvas`; 6.13:1 on `paper` |
| charcoal | #262626 | structural bars ("How they were found", "What is estimated or missing for the 21"), Re-measure first scatter markers, Census dark disc rim | 15.13:1 on `canvas`; 13.88:1 on `paper` |
| ink | #111111 | primary text, Census dark orbit disc, active pills, 3 dark anchor cards, Hold tier, crossing ranges | 18.88:1 on `canvas`; 17.32:1 on `paper`; 3.73:1 on `band:ring` |
| habitable green | #1A8040 | zone bars, Shortlist Observe now markers and table text, Method overlap lens and inside-zone ranges, Census zone leader | 4.99:1 on `canvas`; 4.58:1 on `paper`; 3.78:1 on `ink` |
| green light | #5CD68D | high-contrast green accent exclusively inside `#111111` dark anchor cards (`21` hero, dossier rank, Earth reference line) | 10.30:1 on `ink` |
| green dark | #115C2D | high-contrast deep green headings and links on light grounds ("habitable zone", "Share in the habitable zone", "See its rank") | 8.10:1 on `canvas`; 7.43:1 on `paper` |

Hollow marks (white fill with an ink outline) denote sizes estimated from mass.

Out: cream, amber, blue-slate, navy, neon, gradients, teal-and-gold, purple with cream.

Words in Segoe UI; titles 34 pt Semibold, decks 18 pt, footers 13 pt, nothing under 12 pt.

## Flows

### Open a planet's file

The one stateful flow, held entirely by Power BI's selection state.

```mermaid
stateDiagram-v2
  [*] --> First
  First: File shows rank 1 and the selection hint
  One: File shows the selected planet
  Several: File shows the best-ranked selected planet and says so
  Empty: Selections in hero and table share no planet, file shows rank 1 and says so
  First --> One: click a body, or click or Enter on a table row
  One --> One: select another planet in the same visual
  One --> Several: Ctrl+click a second planet in the same visual
  One --> Empty: Ctrl+click a different planet in the other visual
  Several --> One: plain click on one planet
  Empty --> One: plain click on one planet
  One --> First: click the same planet again, or empty plot space
  Several --> First: clear the selection
```

1. A reader clicks a planet in the hero, or tabs into the ranked table, moves with the arrow keys and presses Enter on a row.
2. Power BI filters FactPlanet by the clicked column; the table highlights the hero where highlight exists.
3. `File Planet Count` and `File Planet Key` read the filtered set, and every planet-file measure reads that one key, so the file never shows a blank or a mix of planets.

### Read the report

The Census (what is out there, where it sits and how it was found) to The Shortlist (the 21 ranked, how sure each is, what to observe first) to The method (what Earth-like means and how 6,470 become 21), through the page navigator at the top right of every page and the routes in the Pages section. Tab order on each page: the header, the navigator, then the regions in reading order.

### Change and verify

```mermaid
flowchart LR
  A[Edit PBIP model TMDL or report PBIR] --> B[Open report/SecondEarth.pbip in Power BI Desktop]
  B --> C[Inspect every page at 1920 x 1080]
  C --> D[Run checks/run_dax.ps1 and checks/write_results.py]
  D --> E[Run checks/recount.py and uv run pytest]
  E --> F[Commit updated model, pages and results]
```

The starter CSVs stay git-ignored, so `checks/recount.py` writes `checks/recount-results.json` with a hash of the CSVs and both result files are committed. Running `uv run pytest` compares the two committed files and fails when the TMDL's hash no longer matches the export's `model_hash`, so a model change without a fresh export cannot pass; the tests that read the CSVs (recount freshness and the audit) run locally when the CSVs are present and report skipped in CI. A visible data visual with no entry in `checks/numbers/<page>.json` fails the coverage test, so every number on a page is recounted. Static text boxes may hold digits only from `checks/static_text/<page>.json`. The recount's sanity checks are Earth's similarity 1.000 and Venus's 0.778 from `RefSolarSystem`, the funnel summing to 6,470, and DAX reproducing `EarthSimilarity` for all 5,835 scored planets (`checks/dax/audit-esi.dax`).

### Export to .pbix

To produce a standalone `.pbix`, open `report/SecondEarth.pbip` in Power BI Desktop, use File > Save as to write a `.pbix` outside the tracked source tree, reopen that file in a fresh Power BI Desktop session, and verify each page and number against the PBIP renders.

## Terms

- PBIP (Power BI Project): a report saved as a folder of text files instead of one binary .pbix, so git can diff it.
- TMDL: the text format of the semantic model (tables, columns, measures) inside a PBIP.
- PBIR: the JSON format of the report pages and visuals inside a PBIP.
- Semantic model: the tables, relationships and measures a report reads.
- Measure: a DAX formula computed when a visual asks for it, so it follows clicks and filters.
- Calculated column and calculated table: DAX evaluated once when the model refreshes, stored like data; used here for values that never change with a click.
- Filter context: the set of rows a measure sees after slicers, filters and clicks.
- Cross-filter and highlight: a click on one visual either filters another to the selection or dims everything else in it.
- Deneb: a custom visual that draws a chart from a Vega or Vega-Lite spec.
- Helper table: a calculated table of drawing points (rings, lines) with no meaning as data.
- Habitable zone: the band of starlight where liquid water could exist (Kopparapu 2014); HZInnerFlux is its hot edge and HZOuterFlux its cold edge.
- Starlight (insolation): the light a planet receives, with Earth = 1.
- Zone position (HZPosition): where a planet's starlight sits on a log scale from 0 (hot edge) to 1 (cold edge); Earth is 0.09 and Mars 0.83.
- Earth Similarity: the organisers' 0 to 1 score from radius and starlight; it carries no uncertainty.
- One-sigma range: the catalogue's error bars, roughly a 68% range.
- Split normal: a bell curve with a different width on each side, used because many errors are lopsided.
- M sin i: a minimum mass from the radial-velocity method, since the orbit's tilt is unknown.
- Recount: the pandas recomputation of every on-page number from the CSVs.
- Model hash: a fingerprint of the TMDL files saved with each export, so stale exports fail.
- Alt text measure: alt text bound to a measure so a screen reader hears the current finding.
- WCAG contrast ratio: how far apart two colours are in brightness; 4.5:1 for text, 3:1 for chart marks.
- Small multiples: one small chart per category, side by side on shared axes.
