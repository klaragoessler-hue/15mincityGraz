import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    #libraries
    #------------------
    import marimo as mo
    import humanized_opening_hours as hoh   # reads OSM opening hours (older package: may print harmless warnings)
    import pandas as pd #tables
    import osmnx as ox #osm data


    from settings import (CRS, DATA, OH_MISSES_AS_OPEN, TIMEPOINTS,
                               osm_load, study_area)

    return (
        CRS,
        DATA,
        OH_MISSES_AS_OPEN,
        TIMEPOINTS,
        hoh,
        osm_load,
        ox,
        pd,
        study_area,
    )


@app.cell
def _(CRS, osm_load, ox, study_area):
    #load supermarkets
    # ------------------------------------------------------------------

    _graz, _graz_wgs, area_wgs = study_area() #from settings, only area_wgs needed -- Graz plus 2 km puffer

    # features_from_polygon ges all OS objects with that Tag -- points and polygons
    _raw = osm_load(
        ox.features_from_polygon, area_wgs, tags={"shop": ["supermarket", "convenience"]}) #tOSM tags
    

    shops_raw = _raw.reset_index().to_crs(CRS) # reset.index puts osm into collums with elemetn and id

    shops_raw["geometry"] = shops_raw.geometry.representative_point() #make polygones to points for routing, representative point -- for sure in the polygon
    print(f"loaded: {len(shops_raw)} shops")
    return (shops_raw,)


@app.cell
def _(pd, shops_raw):
    #clean up remove entries that are not grocery stores
    # ------------------------------------------------------------------
    def _column(df, name): #returns the column or empty one if no OSM tag - no error
        return df[name] if name in df.columns else pd.Series(pd.NA, index=df.index)

    _name = _column(shops_raw, "name").fillna("").astype(str) #name lower case text
    _brand = _column(shops_raw, "brand").fillna("").astype(str) #brand
    _text = (_name + " " + _brand).str.lower() #puts them togehter

    #rules for exclusion - remove
    _drugstore = _text.str.contains(r"\b(?:dm|bipa|müller)\b", regex=True) # \b =word boundaries, finds it as a word not in it
    _kiosk = _text.str.contains(r"kiosk|trafik", regex=True)
    _imbiss = _column(shops_raw, "amenity").notna() | _column(shops_raw, "cuisine").notna()
    _remove = _drugstore | _kiosk | _imbiss

    shops_removed = shops_raw.loc[_remove, ["name", "brand", "shop"]].copy() #loc. from pandas  - selectes collum sor rows from tables
    shops_cleaned = shops_raw.loc[~_remove].copy() # # ~ = NOT: keep all rows that are NOT removed
    print(f"Removed: {len(shops_removed)}, remaining: {len(shops_cleaned)} shops") #len - counts rows

    shops_removed 
    return (shops_cleaned,)


@app.cell
def _(OH_MISSES_AS_OPEN, TIMEPOINTS, hoh, pd, shops_cleaned):
    #opening hours
    # ------------------------------------------------------------------
    def is_open(oh_text, timepoint): #returns true if open, false if cloed or none if not readable or no info
        if not isinstance(oh_text, str) or not oh_text.strip(): #if no OH are given
            return None
        try:
            return bool(hoh.OHParser(oh_text).is_open(timepoint))
        except Exception:      
            return None

    shops = shops_cleaned.copy() # column with the opening hours (empty column if OSM provides none at all)
    _oh = shops["opening_hours"] if "opening_hours" in shops else pd.Series(None, index=shops.index)
    _stat = [] # loop for the two timepoints from settings
    for _k, _time in TIMEPOINTS.items():
        _values = _oh.apply(lambda t, z=_time: is_open(t, z)) #open or not true/false
        _unknown = _values.isna() #marks where unknown - true where not known
        shops[f"open_{_k}"] = _values.where(~_unknown, OH_MISSES_AS_OPEN).astype(bool)  #new collums for open 7 and open17, if ohmisses -- closed from settigns
        _stat.append({
            "Timepoint": _time.strftime("%a %d.%m. %H:%M"),
            "open": int((_values == True).sum()),          # noqa == TRUE (counts only real true counts - no none): E712
            "closed": int((_values == False).sum()),   
            "unknown": int(_unknown.sum()),
            "used as target": int(shops[f"open_{_k}"].sum()),}) #thoses shops that are open during OH
    opening_statistics = pd.DataFrame(_stat)
    opening_statistics
    return (shops,)


@app.cell
def _(DATA, TIMEPOINTS, shops):
    ####save
    # ------------------------------------------------------------------
    _columns = [c for c in ["id", "name", "brand", "shop", "opening_hours"] if c in shops] #only needed collums, only that really excitst
    _columns += [f"open_{k}" for k in TIMEPOINTS] + ["geometry"] #=+appends to list  _columns , geometriy append for routing, location
    shops[_columns].to_file(DATA["supermarkets"], driver="GPKG") #save as GPKG
    print("saved:", DATA["supermarkets"])
    return


if __name__ == "__main__":
    app.run()
