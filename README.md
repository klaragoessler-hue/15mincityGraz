# 15mincityGraz – The 15-minute city for all? Graz edition

Replication of Willberg, Fink & Toivonen (2023) for the city of Graz, Austria.

> Willberg, E., Fink, C., & Toivonen, T. (2023). The 15-minute city for all? – Measuring individual and temporal variations in walking accessibility. *Journal of Transport Geography*, 106, 103521. https://doi.org/10.1016/j.jtrangeo.2022.103521

Original code and walking-speed measurements: https://github.com/DigitalGeographyLab/15_minute_city_for_all_article (Apache 2.0, as stated in its README).

Group project for *Advanced GIS Analysis 2 – Reproducible spatial analysis with Python* (GST.200UB, University of Graz, winter semester 2026/27).

## Research questions

1. What share of Graz’ population can reach an **open supermarket within 15 minutes on foot**, and how does this share change with **age** (adults / elderly), **season** (dry / winter) and **time of day** (17:00 / 07:00)?
2. How do the results compare with those for **Helsinki**?
3. To what extent is the original study **reproducible** with the published code and data?

As in the paper, we calculate **8 models** (2 age groups × 2 seasons × 2 times of day). The code is an independent re-implementation in Python (marimo notebooks), because the original code cannot be run as published.

## Quickstart

Requirements: [uv](https://docs.astral.sh/uv/) and Git. Python 3.14 is installed by uv if needed.

```sh
git clone https://github.com/klaragoessler-hue/15mincityGraz.git
cd 15mincityGraz
uv sync
```

Then run the notebooks **in order (00 → 05)**, either in VS Code (Command Palette → *marimo: open as marimo notebook*, kernel = the project’s `.venv`) or in the terminal:

```sh
uv run marimo edit notebooks/00_population_per_district.py
```

The first run of notebooks 02 and 03 downloads data from OpenStreetMap and can take several minutes. Responses are cached in `data/raw/osmnx_cache/`, so later runs are fast and give the same data.

## Repository structure

```
notebooks/        marimo notebooks 00–05 + settings.py (shared settings)
data/raw/         raw data (downloaded by the notebooks, not in the repo
                  except districts_population.csv)
data/processed/   processed data and results (not in the repo)
figures/          figures created by notebook 05
references/       original code of Willberg et al. + commented versions
report/           report and presentation
```

## Notebooks

| Notebook | What it does | Reads | Writes |
|---|---|---|---|
| `00_population_per_district.py` | downloads the district PDFs of the City of Graz and extracts residents (primary residence) and 70+ per district | – | `data/raw/districts_population.csv` |
| `01_walking_speeds.py` | downloads the walking-speed measurements of the original study and calculates mean speeds per age group (winter: mean of the three road-condition means) | – | `speeds.csv` |
| `02_supermarkets.py` | supermarkets from OSM, cleaning, open at 17:00 / 07:00 from `opening_hours` | – | `supermarkets.gpkg` |
| `03_population_network.py` | walking network, district boundaries, residential buildings with residents | 00 | `walk_network_graz.graphml`, `districts.gpkg`, `residential_buildings.gpkg` |
| `04_accessibility.py` | routing (multi-source Dijkstra), walking times for the 8 models, results per model and district | 01–03 | `results_buildings.gpkg`, `results_models.csv` |
| `05_figures.py` | all figures | 01–04 | `figures/*.png` |

Outputs are written to `data/processed/` unless stated otherwise. Each notebook stops with a clear message if an input from an earlier notebook is missing.

## Data

| Data | Source · licence | Resolution · date | Used in |
|---|---|---|---|
| Population per district and age group | City of Graz, Referat für Statistik: [Bevölkerung nach Bezirken](https://www.graz.at/cms/dokumente/10022937_7771507/8024c4a9/Bev%C3%B6lkerung%20nach%20Bezirken_01.021.2026.pdf), [Bezirksauswertungen](https://www1.graz.at/statistik/Bev%C3%B6lkerung/Bezirksauswertungen/) (`Bezirk_final_01.pdf` … `_17.pdf`) | 17 districts, 10-year age groups · 01.01.2026 | 00 |
| Walking speeds | Willberg et al., GitHub repository (see above) · Apache 2.0 | individual measurements in Helsinki | 01 |
| Supermarkets with opening hours | OpenStreetMap (`shop=supermarket`, `shop=convenience`) · ODbL | points/polygons · OSM state at download | 02 |
| Walking network | OpenStreetMap via OSMnx (`network_type="walk"`) · ODbL | street segments · OSM state at download | 03 |
| District boundaries | OpenStreetMap (`admin_level=9`) · ODbL | 17 polygons | 03 |
| Buildings | OpenStreetMap (`building=*`) · ODbL | footprints | 03 |

`data/raw/districts_population.csv` (from notebook 00, included in the repo):

- `district_nr`, `district`: district number and name (as in OSM, e.g. `Sankt Leonhard`)
- `resident`: present population (primary + secondary residence), for information only
- `resident_pr`: primary residence only – **used for all calculations**
- `age_70plus`: residents (primary residence) aged 70+ (sum of 70–79, 80–89, 90–99, 100+)

### Key preprocessing steps

- **Residential buildings** (notebook 03): buildings with a residential type (`apartments`, `house`, `detached`, `residential`, `terrace`, `semidetached_house`, `bungalow`, `farm`, `dormitory`), or unspecified buildings (`building=yes`) with a house number and no other use (no `shop`, `amenity`, `office`, `craft`, `tourism` or `industrial` tag).
- **Population per building**: no free fine-resolution population grid with age groups is available for Graz, so the residents of each district are distributed to its residential buildings in proportion to their **footprint area**. The district’s 70+ share is applied to each building.
- **Supermarkets** (notebook 02): drugstores (dm, Bipa, Müller), kiosks and tobacconists, and shops with an `amenity` or `cuisine` tag are removed.
- **Opening hours** are evaluated for Tuesday 10.11.2026 at 17:00 and 07:00. Shops without (or with unreadable) opening hours are treated as **closed**.

## Shared settings (`notebooks/settings.py`)

Changes here apply to all notebooks.

| Setting | Value | Meaning |
|---|---|---|
| `CRS` | `EPSG:32633` | projected coordinate system in metres (UTM 33N) |
| `PLACE` | `"Graz, Austria"` | study area (city boundary from OSM) |
| `BUFFER_M` | `2000` | supermarkets and network are also loaded 2 km outside the city boundary (avoids edge effects) |
| `TIMEPOINTS` | Tue 10.11.2026, 17:00 and 07:00 | times for the opening hours (paper: 06:00 instead of 07:00) |
| `OH_MISSES_AS_OPEN` | `False` | shops without opening hours in OSM are treated as closed |
| `WEIGHT` | `"area"` | distribute residents by footprint area (any other value: same number per building) |
| `BORDERS_MIN` | `[10, 15, 20]` | time thresholds in minutes for the result table |

`osm_load()` retries OSM downloads and falls back to mirror Overpass servers if the main server is overloaded.

## Figures (`figures/`)

| Figure | Content |
|---|---|
| A | walking speeds by age group and road condition (Helsinki measurements) |
| B | cumulative accessibility curves for the 8 models (as paper Fig. 4) |
| C | walking time to the nearest open supermarket per residential building, 8 maps |
| D | 15-minute service area from Jakominiplatz for different walking-speed percentiles |
| E | share of the population with an open supermarket within 15 min, Graz vs. Helsinki |
| G | share within 15 min by district, model 1 vs. model 8 (own addition) |
| H | residents under 70 at adult speed vs. residents aged 70+ at elderly speed (own addition) |

## Results (summary)

Share of the population reaching an open supermarket within 15 minutes (`data/processed/results_models.csv`):

| Model | Graz | Helsinki |
|---|---|---|
| 1 – Adults, dry, 17:00 | 89.4 % | 93.4 % |
| 2 – Elderly, dry, 17:00 | 83.7 % | 88.5 % |
| 3 – Adults, dry, 07:00 | 63.1 % | 45.0 % |
| 4 – Elderly, dry, 07:00 | 53.9 % | 38.0 % |
| 5 – Adults, winter, 17:00 | 87.4 % | 91.8 % |
| 6 – Elderly, winter, 17:00 | 81.4 % | 85.9 % |
| 7 – Adults, winter, 07:00 | 59.6 % | 42.2 % |
| 8 – Elderly, winter, 07:00 | 50.9 % | 34.4 % |

Morning in Helsinki: 06:00. **Time of day** (opening hours) has the largest effect in both cities; slower walking speeds and winter conditions reduce accessibility by only a few percentage points.

Note: our model numbering differs from the paper (ours: dry → winter, 17:00 → 07:00). The Helsinki values are matched to our models in notebook 04.

## Deviations from the original

| Original (Helsinki) | Graz | Reason |
|---|---|---|
| 250 m population grid | district population distributed to OSM residential buildings | no free fine-resolution grid with age groups for Graz |
| older people 65+ | 70+ | the City of Graz only provides 10-year age groups |
| 06:00 and 17:00 | 07:00 and 17:00 | at 06:00 only 20 of 251 supermarkets in Graz are open |
| pre-filtered shop data, opening hours undocumented | OSM `opening_hours` | transparent and reproducible |
| Pandana, all origin–destination pairs | NetworkX, multi-source Dijkstra | original network not published; gives the same nearest distance in one step |
| winter speeds: median for elderly, duplicate condition label | mean of three road-condition means for both groups | consistent calculation |
| result percentages typed into the code | calculated from the data | reproducibility |

More details are in the report (`report/`).

## Reproducibility notes

- The Python environment is locked in `uv.lock` (`uv sync` installs exactly these versions).
- All input data are downloaded by the notebooks. OSM data change over time: without the cache in `data/raw/osmnx_cache/`, a new run may give slightly different results.
- `pyproject.toml` sets `link-mode = "copy"` for uv to avoid errors with OneDrive folders on Windows.

## Team

Klara Gössler, Rezső Nagy-Lehoczky, Moritz Zellerer

AI tools were used for explanations, debugging and text improvement; this is described in the appendix of the report.
