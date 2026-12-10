# 15mincityGraz

Reproduktion von Willberg, Fink & Toivonen (2023) für Graz.

> Willberg, E., Fink, C., & Toivonen, T. (2023). The 15-minute city for all? – Measuring individual and temporal variations in walking accessibility. *Journal of Transport Geography*, 106, 103521. https://doi.org/10.1016/j.jtrangeo.2022.103521

Originalcode und Messdaten: https://github.com/DigitalGeographyLab/15_minute_city_for_all_article (Apache 2.0)

## Ziel

Wie viele Grazer:innen erreichen einen **offenen Supermarkt in 15 Minuten zu Fuß** – und wie ändert sich das
mit **Alter** (Erwachsene / Ältere), **Jahreszeit** (trocken / Winter) und **Uhrzeit** (17:00 / 07:00)?
Wie im Paper werden dafür **8 Modelle** berechnet und mit den Ergebnissen für Helsinki verglichen.
Der Code ist eine unabhängige Neuumsetzung in Python (marimo-Notebooks), da der Originalcode nicht direkt lauffähig ist.

## Daten

| Daten | Quelle | erzeugt in |
|---|---|---|
| Einwohner pro Bezirk (Hauptwohnsitze, 70+), Stand 01.01.2026 | Stadt Graz, Referat für Statistik: [Bevölkerung nach Bezirken](https://www.graz.at/cms/dokumente/10022937_7771507/8024c4a9/Bev%C3%B6lkerung%20nach%20Bezirken_01.021.2026.pdf) und [Bezirksauswertungen](https://www1.graz.at/statistik/Bev%C3%B6lkerung/Bezirksauswertungen/Bezirk_final_01.pdf) (`Bezirk_final_01.pdf` … `_17.pdf`) | `00` |
| Gehgeschwindigkeiten (Messungen in Helsinki) | Repository des Originals | `01` |
| Supermärkte mit Öffnungszeiten | OpenStreetMap (`shop=supermarket`, `shop=convenience`) | `02` |
| Fußwegnetz, Bezirksgrenzen, Gebäude | OpenStreetMap (OSMnx) | `03` |

`data/raw/districts_population.csv` (aus Notebook 00, liegt im Repo), Spalten:
- `district_nr`, `district`: Bezirksnummer und Name (wie in OSM, z. B. `Sankt Leonhard`)
- `resident`: anwesende Bevölkerung (Haupt- + Nebenwohnsitze)
- `resident_pr`: nur Hauptwohnsitze (primary residence) – damit wird gerechnet
- `age_70plus`: Hauptwohnsitze ab 70 Jahren (Summe der Altersgruppen 70–79, 80–89, 90–99, 100+)

**Bevölkerung pro Gebäude:** Ein freies Bevölkerungsraster wie in Helsinki gibt es für Graz nicht. Die Einwohner
jedes Bezirks werden deshalb nach **Grundfläche** auf die OSM-Wohngebäude verteilt (dasymetrische Verteilung, Notebook 03).

## Ordnerstruktur

```
data/raw/         Rohdaten (nicht im Repo, werden von den Notebooks geladen)
data/processed/   aufbereitete Daten und Ergebnisse (nicht im Repo)
notebooks/        marimo-Notebooks + settings.py
figures/          Abbildungen (aus Notebook 05)
report/           Bericht
references/       Paper, kommentierter Originalcode
```

## Ausführen

Umgebung einrichten (einmalig): `uv sync`

Die Notebooks bauen aufeinander auf und werden **in dieser Reihenfolge** ausgeführt
(in VS Code: „marimo: open as marimo notebook“ oder im Terminal `uv run marimo edit notebooks/<datei>.py`):

| Notebook | macht | schreibt |
|---|---|---|
| `00_population_per_district.py` | Einwohner + 70+ pro Bezirk aus den PDFs der Stadt Graz | `data/raw/districts_population.csv` |
| `01_walking_speeds.py` | 4 Gehgeschwindigkeiten (Median) aus den Messdaten des Originals | `speeds.csv` |
| `02_supermarkets.py` | Supermärkte aus OSM, Bereinigung, offen um 17:00 / 07:00? | `supermarkets.gpkg` |
| `03_population_network.py` | Fußwegnetz, Bezirke, Wohngebäude mit Einwohnern | `walk_network_graz.graphml`, `districts.gpkg`, `residential_buildings.gpkg` |
| `04_accessibility.py` | Routing (Dijkstra), 8 Modelle, Ergebnis pro Modell und Bezirk, Sensitivität (braucht 01–03) | `results_buildings.gpkg`, `results_models.csv`, `sensitivity.csv` |
| `05_figures.py` | Abbildungen A–G wie im Paper (Fig. 3–6) + eigene Ergänzungen (braucht 01–04) | `figures/*.png` |

Alle Ausgaben außer der CSV aus 00 landen in `data/processed/`.
00, 01 und 02 sind unabhängig voneinander, 03 braucht die CSV aus 00.

Der erste Lauf von 02 und 03 lädt Daten aus OpenStreetMap und kann einige Minuten dauern;
die Antworten werden in `data/raw/osmnx_cache/` gespeichert.

### Gemeinsame Einstellungen (`notebooks/settings.py`)

Änderungen hier gelten für alle Notebooks und sollten in der Gruppe abgesprochen werden.

| Einstellung | Wert | Bedeutung |
|---|---|---|
| `CRS` | `EPSG:32633` | Koordinatensystem in Metern (UTM 33N) |
| `BUFFER_M` | `2000` | Supermärkte und Netz auch 2 km außerhalb der Stadtgrenze |
| `TIMEPOINTS` | Di 10.11.2026, 17:00 und 07:00 | Zeitpunkte für die Öffnungszeiten (Paper: 06:00 statt 07:00) |
| `OH_MISSES_AS_OPEN` | `False` | Supermärkte ohne Öffnungszeiten in OSM gelten als geschlossen |
| `WEIGHT` | `"area"` | Einwohner nach Gebäudefläche verteilen (jeder andere Wert: gleich viele pro Gebäude) |
| `BORDERS_MIN` | `[10, 15, 20]` | Zeitgrenzen in Minuten |

## Ergebnisse (Kurzfassung)

Anteil der Bevölkerung mit offenem Supermarkt in ≤ 15 min (`data/processed/results_models.csv`):

| Modell | Graz | Helsinki |
|---|---|---|
| 1 – Erwachsene, trocken, 17:00 | 89.4 % | 93.4 % |
| 8 – Ältere, Winter, 07:00 (Helsinki: 06:00) | 50.9 % | 34.4 % |

Die **Uhrzeit** (Öffnungszeiten) hat in Graz den größten Einfluss; Alter und Winter verschlechtern die Erreichbarkeit zusätzlich.

## Abweichungen vom Original

| Original (Helsinki) | Graz | Grund |
|---|---|---|
| 250-m-Bevölkerungsraster | OSM-Wohngebäude + Bezirksbevölkerung | kein freies Raster für Graz |
| ältere Bevölkerung 65+ | 70+ | Stadt Graz weist nur 10-Jahres-Gruppen aus |
| 06:00 und 17:00 | 07:00 und 17:00 | in Österreich um 6 Uhr fast alles geschlossen |
| Öffnungszeiten nicht dokumentiert | OSM `opening_hours` | nachvollziehbar |
| Pandana, alle Start-Ziel-Paare | NetworkX, Multi-Source-Dijkstra | einfacher, gleiches Ergebnis |
| Prozentwerte im Code eingetippt | aus den Daten berechnet | Reproduzierbarkeit |

## Team
