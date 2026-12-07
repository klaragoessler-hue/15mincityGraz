import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    ##libraries
    #--------------

    import marimo as mo
    import pandas as pd #tables
    import geopandas as gpd #tables with geometry, projections and spatials joins
    import osmnx as ox #for loading data from osm
    from settings import (CRS, DATA, WEIGHT, osm_load, check_input, study_area) #loading settings

    return CRS, DATA, WEIGHT, check_input, gpd, osm_load, ox, pd, study_area


@app.cell
def _(study_area):
    #study area
    # ----------------
    graz, graz_wgs, area_wgs = study_area() #from settings
    print(f"Area Graz: {graz.area.iloc[0] / 1e6:.1f} km²") #print only first element _iloc
    return area_wgs, graz_wgs


@app.cell
def _(CRS, DATA, area_wgs, osm_load, ox):
    #walking network from OSM
    # ------------------------------------------------------------------

    if DATA["network"].exists():
        G = ox.load_graphml(DATA["network"])   # if already exsits take saved one otherwise download from osm
    else:
        G = osm_load(ox.graph_from_polygon, area_wgs, network_type="walk") #only walkable
        G = ox.project_graph(G, to_crs=CRS)    # nodes coordinates to meter
        ox.save_graphml(G, DATA["network"])

    print(f"residential network: {G.number_of_nodes():,} nodes, {G.number_of_edges():,} edges")
    return


@app.cell
def _(CRS, DATA, check_input, graz_wgs, osm_load, ox, pd):
    #districts and residents
    # -----------------------------------------------------
    _borders = osm_load(ox.features_from_polygon, graz_wgs, tags={"admin_level": "9"}) #loading distric borders from 17 districts inside graz
    _borders = _borders.reset_index() #normal collums like with the supermarkets
    # keep only level-9 areas (polygons), keep name + geometry, rename name -> district, convert to metres
    _districts_geo = _borders[(_borders["admin_level"] == "9") & _borders.geom_type.isin(["Polygon", "MultiPolygon"])][["name", "geometry"]].rename(columns={"name": "district"}).to_crs(CRS)
    _csv = pd.read_csv(check_input("districts_csv", "00"), sep=";") #get populationdata from notebook 00
    districts = _districts_geo.merge(_csv, on="district", how="inner") #joins only districts in table with popilation (csv)


    assert len(districts) == 17, f"only {len(districts)} districts matched – check!"
    districts.to_file(DATA["districts"], driver="GPKG") #save as gpkg
    districts.sort_values("district_nr") #from 1 to 17
    return (districts,)


@app.cell
def _(CRS, DATA, WEIGHT, districts, gpd, graz_wgs, osm_load, ox, pd):
    #residential buildings ++ residents
    # ------------------------------------------------------------------
    _all = osm_load(ox.features_from_polygon, graz_wgs, tags={"building": True}).reset_index() #all buildings in graz without buffer
    _all = _all[_all.geom_type.isin(["Polygon", "MultiPolygon"])].to_crs(CRS) #keep only polygones in m

    def _sp(name): #get collums or empty one with no tag in osm
            return _all[name] if name in _all.columns else pd.Series(pd.NA, index=_all.index)

    _residential_types = {"apartments", "house", "detached", "residential", "semidetached_house",
                              "terrace", "bungalow", "dormitory", "farm"} # rule 1: residental buildings with these tags in osm
    _type = _sp("building") #in collum building
    _is_residential_type = _type.isin(_residential_types) #checks for each building if type is listed

    _use = pd.Series(False, index=_all.index) #other usage
    for _tag in ["shop", "amenity", "office", "craft", "tourism", "industrial"]: #excludes this tags..
            _use |= _sp(_tag).notna() #is true if tagged

    _is_address = (_type == "yes") & _sp("addr:housenumber").notna() & ~_use #rule 2: building=yes + has a house number + no other use (shop, office, ...) 

    _residential = _all.loc[_is_residential_type | _is_address, ["building", "geometry"]].copy() #residential table with resitental buildings
    _residential["area_m2"] = _residential.geometry.area                # area in m² for weighting

    _residential["selection"] = _is_residential_type[_residential.index].map(
            {True: "residential_type", False: "yes+housenumber"}) #how selected rule 1 = true or 2 =false
    _residential["geometry"] = _residential.geometry.representative_point()   # buildings to points for routing

    _residential = gpd.sjoin(       #spatial join
            _residential,           #building points
            districts[["district", "resident_pr", "age_70plus", "geometry"]], #districts with pr residents, 70+, area..
            predicate="within", how="inner",
        ).drop(columns="index_right") #remove column created by sjoin

    _residential["weight"] = _residential["area_m2"] if WEIGHT == "area" else 1.0 #weight = area as in settings
    _sum = _residential.groupby("district")["weight"].transform("sum") #sum of weight per district
    _residential["residents"] = _residential["resident_pr"] * _residential["weight"] / _sum ## residents per building = district population × weight / sum of weights in the district
    # -> all buildings of a district together give exactly the district population

    # Elderly per buidling = residents from buiding × share 70+ in the district
    _residential["residents_70plus"] = (
            _residential["residents"]
            * _residential["age_70plus"]
            / _residential["resident_pr"])

    ##table with varibales mentioned down and saved as gpkg
    residential_buildings = _residential[["building", "selection", "district", "area_m2",
                                              "residents", "residents_70plus", "geometry"]].reset_index(drop=True) #reset index - new listing
    residential_buildings.to_file(DATA["residential_buildings"], driver="GPKG")

    print(f"OSM buildings total: {len(_all):,} -> residential buildings: {len(residential_buildings):,}")
    print(f"Distributed population: {residential_buildings['residents'].sum():,.0f}"
              f" (target: {districts['resident_pr'].sum():,})")
    print("Saved:", DATA["residential_buildings"])

    # check table per district: sums must equal the district values
    # .agg(new_name=(column, function), ...) calculates several values per district at once
    residential_buildings.groupby("district").agg( #buildings per district
            buildings=("residents", "size"),
            of_which_residential_type=("selection", lambda s: int((s == "residential_type").sum())), #selevted by rule 1
            residents=("residents", "sum"), #distributed resitents
            residents_70plus=("residents_70plus", "sum"), #distributet residents 70+
        ).round(0)
    return


if __name__ == "__main__":
    app.run()
