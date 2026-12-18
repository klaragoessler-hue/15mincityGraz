# 15mincityGraz

Replication of Willberg, Fink & Toivonen (2023), "The 15-minute city for all?", for Graz.
We calculate how many residents can reach an open supermarket within 15 minutes on foot,
depending on age, season and time of day.

Original paper: https://doi.org/10.1016/j.jtrangeo.2022.103521
Original code and data: https://github.com/DigitalGeographyLab/15_minute_city_for_all_article

## Quickstart

You need Git and uv.

```sh
git clone https://github.com/klaragoessler-hue/15mincityGraz.git
cd 15mincityGraz
uv sync
```

Run the notebooks in order, first the settings and then from 00 to 05. In VS Code, open a notebook with
"marimo: open as marimo notebook" and select the `.venv` of the project as kernel.
Or run it in the terminal, for example:

```sh
uv run marimo edit notebooks/00_population_per_district.py
```

The first run of notebooks 02 and 03 downloads data from OpenStreetMap and can take a few minutes.
The data are cached in `data/raw/osmnx_cache/`.

## Notebooks

`settings.py` contains the settings that all notebooks use (time points, buffer, coordinate system, file paths).

- `00_population_per_district.py`: downloads the population PDFs of the City of Graz and gets the residents and the residents aged 70+ for each district.
- `01_walking_speeds.py`: downloads the walking speed measurements of the original study and calculates the mean speed for adults and elderly, in dry and winter conditions.
- `02_supermarkets.py`: downloads the supermarkets from OpenStreetMap, removes shops that are not grocery stores and checks which ones are open at 17:00 and 07:00.
- `03_population_network.py`: downloads the walking network, the district boundaries and the residential buildings, and distributes the residents of each district to its buildings by footprint area.
- `04_accessibility.py`: calculates the walking distance from every building to the nearest open supermarket, the walking times for the 8 models and the results.
- `05_figures.py`: creates all figures.



## Repository structure

- `notebooks/`: the notebooks and `settings.py`
- `data/raw/`: downloaded raw data
- `data/processed/`: processed data and results
- `figures/`: the figures from notebook 05
- `references/`: the original code from Willberg et al. 


## Figures

- A: walking speeds by age group and road condition (Helsinki measurements)
- B: cumulative accessibility curves for the 8 models
- C: maps of the walking time to the nearest open supermarket for each model
- D: 15-minute service area from Jakominiplatz for different walking speeds
- E: share of the population reaching an open supermarket within 15 minutes, Graz and Helsinki
- F: share within 15 minutes by district, model 1 and model 8
- G: residents under 70 and aged 70+, each at their own walking speed

## Team

Klara Gössler, Rezső Nagy-Lehoczky, Moritz Zellerer, Vásárhelyi Zsombor Benede
