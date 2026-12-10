"""
settings for all notebooks
--------------------------
Notebooks and their outputs

    00_population_per_district.py    -> data/raw/districts_population.csv
    01_walking_speeds.py             -> data/processed/speeds.csv
    02_supermarkets.py               -> data/processed/supermarkets.gpkg
    03_population_network.py         -> data/processed/walk_network_graz.graphml
                                        data/processed/districts.gpkg
                                        data/processed/residential_buildings.gpkg
    04_accessibility.py             ->  data/processed/results_buildings.gpkg
                                        data/processed/results_models.csv
                                        data/processed/sensitivity.csv
"""
import time #for timeout and waiting times
from datetime import datetime #needed for opening hours for supermarkets
from pathlib import Path # for file path

import osmnx as ox # for getting osm data

#filepath
# ----------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"              # raw data (osm data stored locally)
PROCESSED = ROOT / "data" / "processed"  # results, also stored locally
RAW.mkdir(parents=True, exist_ok=True)  #creates folder if not existing yet, ok true - if already exists
PROCESSED.mkdir(parents=True, exist_ok=True)

#data handover
DATA = {
    "districts_csv": RAW / "districts_population.csv",            # in 00
    "speeds": PROCESSED / "speeds.csv",                         # in 01
    "supermarkets": PROCESSED / "supermarkets.gpkg",            # in 02
    "network": PROCESSED / "walk_network_graz.graphml",            # in 03
    "districts": PROCESSED / "districts.gpkg",                      # in 03
    "residential_buildings": PROCESSED / "residential_buildings.gpkg",            # in 03
    "results_buildings": PROCESSED / "results_buildings.gpkg",  # in 04
    "results_models": PROCESSED / "results_models.csv",     # in 04
    "sensitivity": PROCESSED / "sensitivity.csv", }          # in 04
# spatial settings
# ----------------------------------------------------------------------------

CRS = "EPSG:32633" #coordinate system UTM Zone 33N in meters 

PLACE = "Graz, Austria" #study area
BUFFER_M = 2000 #buffer for locations near city boarder in m


# model settings
# ----------------------------------------------------------------------------
#opening hours - set to 7-17 o'clock
TIMEPOINTS = {
    "17": datetime(2026, 11, 10, 17, 0),
    "07": datetime(2026, 11, 10, 7, 0),}

OH_MISSES_AS_OPEN = False #supermarkets whithout opening hours in OSM treated as closed

WEIGHT = "area" # Distribution of district population to buildings (own step, not in the paper

BORDERS_MIN = [10, 15, 20] #walking boaders minumim in minutes

SPEED_URL = ("https://raw.githubusercontent.com/DigitalGeographyLab/"
             "15_minute_city_for_all_article/HEAD/data/") #URL for walking speed data from original code


# OSMnx: settings
# -------------------------------------

ox.settings.use_cache = True #saves locally, used if runned again
ox.settings.cache_folder = str(RAW / "osmnx_cache") #folder directory
ox.settings.requests_timeout = 600 #600s timeout
ox.settings.log_console = False #no detailed OSM messages


OVERPASS_SERVER = [                                 
    "https://overpass-api.de/api",                    # main server
    "https://maps.mail.ru/osm/tools/overpass/api",    # mirror
    "https://overpass.private.coffee/api",            # mirrir 
    ] #if main is overloaded osm_load() retries and falls back to mirror servers with the same data


# *args   = collects all extra values without a name (e.g. the polygon)
# **kwargs = collects all extra values with a name (e.g. tags={...}, network_type="walk")
# Both are passed on unchanged to the OSMnx function
def osm_load(function, *args, attempts_per_server=2, **kwargs): #OSMnx download function and retries it on server errors, 2 trys per server
    last_error = None
    for server in OVERPASS_SERVER: #chooses every server step by step
        ox.settings.overpass_url = server 
        ox.settings.overpass_rate_limit = server.startswith("https://overpass-api.de")
        for attempt in range(attempts_per_server):
            try:
                return function(*args, **kwargs)
            except Exception as error:       # time out error..
                last_error = error
                print(f"  OSM-Server {server} not available ({type(error).__name__}),"
                      " next attempt ...")
                time.sleep(15 * (attempt + 1)) #time gets longer each time it fails
    raise last_error #if every server fails


def study_area(): #study area
    graz = ox.geocode_to_gdf(PLACE).to_crs(CRS) #gdf of city boundary to utm in meters
    graz_area = graz.buffer(BUFFER_M)            #buffer
    graz_wgs = graz.to_crs(4326).geometry.iloc[0] #gdf of graz back to wgs
    graz_area_wgs = graz_area.to_crs(4326).iloc[0] #buffer in wgs
    return graz, graz_wgs, graz_area_wgs


def check_input(key, notebook): #stops if infput file is missing
    file = DATA[key] #name of missing data
    if not file.exists():
        raise FileNotFoundError(
            f"{file.name} not found. run {notebook} first.")
    return file
