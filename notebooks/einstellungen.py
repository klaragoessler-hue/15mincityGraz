"""
GEMEINSAME EINSTELLUNGEN für alle Notebooks (00 bis 05).

WARUM eine eigene Datei?
Vier Leute arbeiten an verschiedenen Notebooks. Damit am Ende alles zusammenpasst,
müssen alle mit denselben Werten rechnen: gleiches Koordinatensystem, gleiche
Zeitpunkte, gleiche Dateinamen. Diese Werte stehen deshalb NUR HIER.
Jedes Notebook holt sie sich mit z. B.:

    from einstellungen import CRS, ZEITPUNKTE, DATEIEN

Wer hier etwas ändert, ändert es für alle -> vorher in der Gruppe absprechen!

ÜBERSICHT: Welches Notebook macht was und übergibt welche Datei?

    00_bevoelkerung_bezirke.py  -> data/raw/bezirke_bevoelkerung.csv
    01_gehgeschwindigkeiten.py  -> data/processed/speeds.csv
    02_supermaerkte.py          -> data/processed/supermaerkte.gpkg
    03_netz_bevoelkerung.py     -> data/processed/walk_network_graz.graphml
                                   data/processed/bezirke.gpkg
                                   data/processed/wohngebaeude.gpkg
    04_erreichbarkeit.py        -> data/processed/ergebnis_gebaeude.gpkg
       (braucht 01, 02, 03)        data/processed/ergebnis_modelle.csv
                                   data/processed/sensitivitaet.csv
"""
import time
from datetime import datetime
from pathlib import Path

import osmnx as ox

# ----------------------------------------------------------------------------
# ORDNER
# ----------------------------------------------------------------------------
# Diese Datei liegt in <repo>/notebooks/ -> der Repo-Ordner ist eine Ebene höher.
# __file__ = Pfad dieser Datei; .resolve() = vollständiger Pfad;
# .parent = übergeordneter Ordner (1x: notebooks/, 2x: Repo-Ordner)
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"              # Rohdaten (nicht im Git, außer kleiner CSV)
PROCESSED = ROOT / "data" / "processed"  # Zwischen- und Endergebnisse (nicht im Git)
# Ordner anlegen, falls sie fehlen (parents=True: auch Zwischenordner,
# exist_ok=True: kein Fehler, wenn es sie schon gibt)
RAW.mkdir(parents=True, exist_ok=True)
PROCESSED.mkdir(parents=True, exist_ok=True)

# Alle Dateien, die zwischen den Notebooks weitergegeben werden.
# Ein Notebook SCHREIBT eine Datei, ein späteres LIEST sie.
DATA = {
    "districts_csv": RAW / "districts_population.csv",            # von 00
    "speeds": PROCESSED / "speeds.csv",                         # von 01
    "supermarkets": PROCESSED / "supermarkets.gpkg",            # von 02
    "network": PROCESSED / "walk_network_graz.graphml",            # von 03
    "districts": PROCESSED / "districts.gpkg",                      # von 03
    "residential_buildings": PROCESSED / "residential_buildings.gpkg",            # von 03
    "results_buildings": PROCESSED / "results_buildings.gpkg",  # von 04
    "results_models": PROCESSED / "results_models.csv",     # von 04
    "sensitivity": PROCESSED / "sensitivity.csv",           # von 04
}

# ----------------------------------------------------------------------------
# RÄUMLICHE EINSTELLUNGEN
# ----------------------------------------------------------------------------
# Koordinatensystem für alle Berechnungen: UTM Zone 33N.
# WARUM: Koordinaten in METERN -> Distanzen, Flächen und Puffer direkt in m.
CRS = "EPSG:32633"

# Untersuchungsgebiet: Stadt Graz. Für Wegenetz und Supermärkte zusätzlich 2 km Puffer,
# damit Supermärkte knapp hinter der Stadtgrenze (Seiersberg, Raaba ...) mitzählen.
PLACE = "Graz, Austria"
BUFFER_M = 2000

# ----------------------------------------------------------------------------
# MODELL-EINSTELLUNGEN
# ----------------------------------------------------------------------------
# Zeitpunkte für die Öffnungszeiten: ein normaler Dienstag (kein Feiertag).
# Paper: 17:00 und 06:00. In Österreich hat um 06:00 fast nichts offen -> 07:00.
# Der Schlüssel ("17", "07") taucht in Spaltennamen auf: offen_17, dist_07 ...
TIMEPOINTS = {
    "17": datetime(2026, 11, 10, 17, 0),
    "07": datetime(2026, 11, 10, 7, 0),
}

# Supermärkte OHNE Öffnungszeiten in OSM: WH = Without
#   False -> gelten als geschlossen (vorsichtig)   True -> gelten als offen (großzügig)
WH_MISSES_AS_OPEN = False

# Verteilung der Bezirksbevölkerung auf Wohngebäude:
#   "flaeche" -> proportional zur Grundfläche   "gleich" -> jedes Gebäude gleich viele
WEIGHT = "area"

# Gehzeit-Grenzen für die Auswertung in Minuten (wie im Paper)
BORDERS_MIN = [10, 15, 20]

# Messdaten der Gehgeschwindigkeiten (Original-Repo der Autor:innen, Apache 2.0)
SPEED_URL = ("https://raw.githubusercontent.com/DigitalGeographyLab/"
             "15_minute_city_for_all_article/HEAD/data/")

# ----------------------------------------------------------------------------
# OSMnx: CACHE und ROBUSTE DOWNLOADS
# ----------------------------------------------------------------------------
# use_cache: jede Antwort der OSM-Server wird in data/raw/osmnx_cache gespeichert.
# Beim nächsten Lauf wird die lokale Datei verwendet statt neu zu laden.
ox.settings.use_cache = True
ox.settings.cache_folder = str(RAW / "osmnx_cache")
ox.settings.requests_timeout = 600
ox.settings.log_console = False

# Die öffentlichen Overpass-Server (liefern die OSM-Daten) sind oft überlastet
# ("502 ... server is currently at capacity"). Dann probieren wir es erneut
# und weichen auf Spiegelserver mit denselben Daten aus.
OVERPASS_SERVER = [
    "https://overpass-api.de/api",                    # Hauptserver
    "https://maps.mail.ru/osm/tools/overpass/api",    # Spiegelserver
    "https://overpass.private.coffee/api",            # Spiegelserver
]


# *args / **kwargs nehmen beliebig viele weitere Argumente an und reichen sie
# unverändert an die OSMnx-Funktion weiter (z. B. das Polygon und tags={...}).
def osm_load(function, *args, attempts_per_server=2, **kwargs):
    """Ruft eine OSMnx-Downloadfunktion auf und wiederholt sie bei Serverfehlern.

    Beispiel:  osm_load(ox.features_from_polygon, polygon, tags={"shop": "supermarket"})
    """
    last_error = None
    for server in OVERPASS_SERVER:
        ox.settings.overpass_url = server
        # Nur der Hauptserver hat den Status-Endpunkt, über den OSMnx Wartezeiten abfragt
        ox.settings.overpass_rate_limit = server.startswith("https://overpass-api.de")
        for attempt in range(attempts_per_server):
            try:
                return function(*args, **kwargs)
            except Exception as error:       # Serverfehler, Zeitüberschreitung ...
                last_error = error
                print(f"  OSM-Server {server} not available ({type(error).__name__}),"
                      " next attempt ...")
                # Wartezeit wächst mit jedem Versuch: 15 s, 30 s, ...
                time.sleep(15 * (attempt + 1))
    # Alle Server und Versuche erfolglos -> den letzten Fehler anzeigen
    raise last_error


def study_area():
    """city borders of Graz (from OSM) and the area with buffer.

    Return:
        graz       GeoDataFrame of the city borders in the project-CRS (EPSG:32633)
        graz_wgs   Polygon of the city in WGS84    -> for OSM-Downloads in the city area
        area_wgs Polygon city + buffer, WGS84 -> for OSM-Downloads with buffer
    (OSMnx expects Polygons for Downloads in WGS84 = Longitude/Latitude.)
    """
    graz = ox.geocode_to_gdf(PLACE).to_crs(CRS)
    gebiet = graz.buffer(BUFFER_M)               # Puffer in Metern -> geht nur im Meter-CRS
    graz_wgs = graz.to_crs(4326).geometry.iloc[0]
    area_wgs = gebiet.to_crs(4326).iloc[0]
    return graz, graz_wgs, area_wgs


def check_input(key, notebook):
    """Bricht mit einer verständlichen Meldung ab, wenn eine Eingabedatei fehlt."""
    file = DATA[key]
    if not file.exists():
        raise FileNotFoundError(
            f"{file.name} fehlt. Bitte zuerst Notebook {notebook} ausführen.")
    return file
