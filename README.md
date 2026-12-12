# Find Us A Second Earth: 21 rocky worlds in the zone, 5 ready to observe.

My entry in Round 2 of the Power BI Dataviz World Champs 2027. [Read the contest post](https://community.fabric.microsoft.com/discussions/pbi_contestsgallery/find-us-a-second-earth-21-rocky-worlds-in-the-zone-5-ready-to-observe-/5466929).

## About the contest

I built this report as my entry in the Power BI Dataviz World Champs 2027, a data visualisation contest Microsoft runs on the Fabric Community, on the path to FabCon Atlanta 2027.

The [Round 2 brief](https://community.fabric.microsoft.com/blog/community_blog/power-bi-dataviz-world-champs-2027--round-2/5436958), "Find Us a Second Earth", gave entrants the organisers' NASA Exoplanet Archive snapshot of 6,470 planets. It asked for a Power BI report of 2 to 5 pages at 1920 x 1080, including pages named The Census and The Shortlist, that says which planets are Earth-like, explains what "Earth-like" means and shows how sure we can be.

Judges score entries out of 50: Insightfulness (10), Visual Effectiveness (10), Analytical Quality (10), Accessibility (10), Creativity and Innovation (5) and Fair Play (5).

## Second Earth

Kepler-1649 c is my first pick for telescope time. Of 6,470 planets in the organisers' NASA catalogue, 21 meet their baseline Earth-like definition. Each has a best-estimate radius of 0.5 to 1.6 times Earth's. Its best-estimate starlight puts it in its star's habitable zone (where surface water could stay liquid), and its star is between 2,300 and 7,500 K (the Sun is 5,772 K).

I'd observe five now. Each is a confirmed planet with a measured radius. Its recorded size and starlight ranges stay inside those limits. Bookmark views that add analysis count as pages, so I skipped bookmarks and left extra switches off the canvas.

### The Census

I wanted the opening page to feel like looking down on orbits in space. On a black disc, I placed planets relative to their own stars' habitable zones, using one green band to compare worlds around different stars. For the palette, green reminded me of grass on Earth, the black is space, and white fills the background on every page, so the dark disc stands out. White discs mark the 21 candidates.

- Of 5,790 placed planets, 5,248 are too hot, 188 sit in the zone (21 rocky-sized) and 354 are too cold.
- Another 680 stay off the disc because they lack a usable starlight value or recorded zone edges.
- Astronomers found 86% of the too-hot planets by transit (watching for dips in light as a planet passes in front of its star). Short orbits are easier to spot this way.
- Inside the zone, astronomers found 74% by radial velocity (tracking a star's wobble), which estimates mass without measuring radius.

### The Shortlist

My Power BI pages felt too sparse, so I redesigned them. My semicircular protractor showed all 21 planets but labelled only the 5 I'd observe now. Without the other 16 names, readers couldn't compare those planets. My table now shows all 21 by name. I grouped candidates by next action, then ranked each group by Earth similarity (how closely size and starlight match Earth's).

- Four tiers split the 21 into 5 Observe now, 6 Re-measure first, 7 Measure size first and 3 Hold (astronomers still dispute whether these planets exist).
- I kept distance out of the ranking and plotted it beside the table. The 9 nearest candidates have estimated sizes. For 8 of the 9, I had only a lower limit on mass, so their sizes could be larger than estimated.
- The catalogue gives Kepler-62 f a literal 0 starlight error. Calling that "not recorded" felt like making excuses, so I labelled it "error given as 0" with no percentage.

### The method

I drew one circle for each test. The 21 planets where all three overlap are my shortlist. Of the 1,207 rocky-sized planets, 1,103 are too hot. Then I tested five rankings.

- Kepler-1649 c came first in four of the five rankings. It is 301 light years away, with a measured radius of 1.06 times Earth's (0.96 to 1.21). Its recorded starlight range stays within the habitable zone (an estimated 92% chance).
- TOI-700 d came first on Earth similarity alone (0.925). Its best estimate sits inside the zone, close enough to the hot edge that part of its starlight range extends outside. I'd measure its starlight again.

### Checking the numbers

In Python (pandas), I recalculated every number on the pages from the organisers' raw CSVs, without Power BI. I exported the report's values with 95 DAX queries and confirmed they matched. I saved the final .pbix, reopened it in Power BI, reran the queries and checked each page. Everything matched.

## Pages

![The Census](images/the-census.png)

*The Census: all 5,790 placed planets arranged by star type around a shared habitable-zone band, with the 21 candidates marked as white discs.*

![The Shortlist](images/the-shortlist.png)

*The Shortlist: all 21 candidates ranked by action tier and Earth similarity alongside distance, data-gap counts and a planet detail card.*

![The method](images/the-method.png)

*The method: area-scaled circles for the three tests, a five-ranking sensitivity matrix and habitable-zone starlight ranges for the top picks.*

## Interacting with the report

![The Census arranged by distance](images/census-by-distance.png)

*Arranged by distance: clicked Distance on the Arrange by switcher to regroup the orbit disc and habitable-zone bars into three distance bands.*

![The Census filtered to Sun-like stars](images/census-sun-like-stars.png)

*Filtered to Sun-like stars: clicked Sun-like stars in the habitable-zone share chart to cross-filter discovery counts and show the nearest miss (Kepler-452 b).*

![Planet hover card for TRAPPIST-1 e](images/census-hover-card.png)

*Hover card: hovered over TRAPPIST-1 e on the orbit disc to open the custom Planet card tooltip with size and habitable-zone range bars.*

![The Shortlist with Proxima Cen b selected](images/shortlist-proxima-cen-b.png)

*Shortlist selection: clicked Proxima Cen b on The Census and followed the drill-through button to inspect its detail card on The Shortlist.*

## Tech stack

- Power BI Desktop, saved as a PBIP project (PBIR report and TMDL semantic model)
- DAX measures, calculated columns and DAX queries used to export values
- Python with pandas for the independent recount of every figure
- pytest for tests
- uv for the Python environment
- ruff for linting
- Data source: the organisers' NASA Exoplanet Archive snapshot

## Running the checks

I did not include the organisers' CSV files in this repository. To run the full recount and audit tests locally, download the starter CSV zip from the [Round 2 contest post](https://community.fabric.microsoft.com/blog/community_blog/power-bi-dataviz-world-champs-2027--round-2/5436958) and unzip the five CSV files into `data/starter/earth2_csv/` (which is git-ignored), or place them in another folder and set `SECOND_EARTH_STARTER_DIR`.

Install the Python environment:

```bash
uv sync
```

Run the full test suite against the starter CSVs (PowerShell):

```powershell
$env:SECOND_EARTH_STARTER_DIR = "path/to/earth2_csv"
uv run pytest
```

Or in Bash:

```bash
SECOND_EARTH_STARTER_DIR=path/to/earth2_csv uv run pytest
```

Without the starter CSVs, run the report, theme, contrast and committed-export tests only:

```bash
uv run pytest -m "not starter"
```

To rerun the linter, recount or data audit directly:

```bash
uv run ruff check .
uv run python checks/recount.py
uv run python checks/audit.py
```

## Credits

Data from the NASA Exoplanet Archive via the contest organisers; habitable-zone edges from Kopparapu et al. 2014.
