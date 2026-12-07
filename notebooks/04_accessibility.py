import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    #libraries....
    # ------------------------------------------------------------------

    import marimo as mo
    import numpy as np #for speeds
    import pandas as pd #tables
    import geopandas as gpd #geodata
    import networkx as nx #graphes --dijkstra
    import osmnx as ox #load osm data
    import matplotlib.pyplot as plt
    from settings import DATA, BORDERS_MIN, TIMEPOINTS, check_input #fro settings

    return BORDERS_MIN, DATA, TIMEPOINTS, check_input, gpd, np, nx, ox, pd, plt


@app.cell
def _(check_input, gpd, ox, pd):
    #loading input from other notebooks
    # ----------------------------------------------
    _speeds = pd.read_csv(check_input("speeds", "01"), sep=";") #walking speed from notebook 01
    SPEEDS_KMH = dict(zip(_speeds["key"], _speeds["kmh"])) # zip pairs the two columns, dict turns them into {"ad_dry": 5.16, "old_dry": 4.26, ...} table

    shops = gpd.read_file(check_input("supermarkets", "02")) #supermarkets with oh from 02
    G = ox.load_graphml(check_input("network", "03")) #walking network from 03
    residential_buildings = gpd.read_file(check_input("residential_buildings", "03")) #residentail building with residents from 04
    districts = gpd.read_file(check_input("districts", "03")) #for maps

    print("Speeds (km/h):", SPEEDS_KMH)
    print(f"Supermarkets: {len(shops)}, Residential buildings: {len(residential_buildings):,},"
          f" Network: {G.number_of_nodes():,} nodes") 
    return G, SPEEDS_KMH, districts, residential_buildings, shops


@app.cell
def _(G, ox, residential_buildings, shops):
    ##sanpping buildings and supermarkets to nearest nodes from network
    #---------------------------------------------------------------------

    buildings_network = residential_buildings.copy()
    _n, _d = ox.distance.nearest_nodes( #neares node to ech building
        G, buildings_network.geometry.x, buildings_network.geometry.y, return_dist=True) ##coord. from each building and returns distance
    # nearest_nodes returns 2 lists- the nearest noede (n) and distance (d)
    buildings_network["node"], buildings_network["dist_to_node_m"] = _n, _d #saved as new collumns

    shops_network = shops.copy() #same for supermarkets
    _n, _d = ox.distance.nearest_nodes(
        G, shops_network.geometry.x, shops_network.geometry.y, return_dist=True)
    shops_network["node"], shops_network["dist_to_node_m"] = _n, _d

    # how far are buildings / shops from the network? (this gap is not added to the walking time, as in the paper)
    # median = middle value; quantile(.95) = 95 % of the buildings are closer than this value
    print(f"Distance to nearest building -> nodes: median {buildings_network.dist_to_node_m.median():.0f} m,"
          f" 95 % under {buildings_network.dist_to_node_m.quantile(.95):.0f} m")
    print(f"Distance to nearest shop -> nodes: median {shops_network.dist_to_node_m.median():.0f} m")
    return buildings_network, shops_network


@app.cell
def _(G, TIMEPOINTS, buildings_network, nx, shops_network):
    #routing--- dsitance from residential buildings to nearest open supermarket
    # ------------------------------------------------------------------
    routing = buildings_network.copy()
    for _k in TIMEPOINTS: #loop over two timepoints
        _open = shops_network[f"open_{_k}"].astype(bool) #column from notebook02 open 
        _sources = set(shops_network.loc[_open, "node"]) #source starting node -- open supermarket
        _dist = nx.multi_source_dijkstra_path_length(G, _sources, weight="length") #dijkstra - weight is length
                            #starts at all open supermarkets at the same time and spreads out along graph - nearest node is reached first
        routing[f"dist_{_k}"] = routing["node"].map(_dist) #each buildings gets distance to nearest node in the graph
    
        print(f"{_k} o'clock: {int(_open.sum())} open supermarkets,"
              f" median-distance {routing[f'dist_{_k}'].median():.0f} m,"
              f" not reachable: {routing[f'dist_{_k}'].isna().sum()} buildings")
    return (routing,)


@app.cell
def _(SPEEDS_KMH, pd, routing):
    # the 8 models: walking time = distance / walking speed
    # ------------------------------------------------
    # numbering as in the paper (Fig. 2 / Fig. 4): 1 = best case, 8 = worst case
    # "07" = early morning (paper: 06:00)

    MODELS = pd.DataFrame([  # table of the 8 models
        # nr, age, season, time, key for speed
        (1, "Adults", "dry", "17", "ad_dry"),
        (2, "Elderly", "dry", "17", "old_dry"),
        (3, "Adults", "winter", "17", "ad_winter"),
        (4, "Adults", "dry", "07", "ad_dry"),
        (5, "Elderly", "winter", "17", "old_winter"),
        (6, "Elderly", "dry", "07", "old_dry"),
        (7, "Adults", "winter", "07", "ad_winter"),
        (8, "Elderly", "winter", "07", "old_winter"),
    ], columns=["model", "age", "season", "time", "speed"])

    MODELS["kmh"] = MODELS["speed"].map(SPEEDS_KMH)  # look up walking speeds from notebook 01 -> new column kmh

    model_results = routing.copy()  # buildings + distances -- gets the walking times
    for _, _m in MODELS.iterrows():  # 8 loops, one per model
        _m_per_min = _m.kmh * 1000 / 60  # km/h -> metres per minute
        model_results[f"min_m{_m.model}"] = model_results[f"dist_{_m.time}"] / _m_per_min  # time = distance / speed
    MODELS
    return MODELS, model_results


@app.cell
def _(BORDERS_MIN, MODELS, model_results, pd):
    # results: share of residents reaching an open supermarket within 10 / 15 / 20 min
    # ------------------------------------------------------------------
    _res = model_results["residents"] #residents per building from 03
    _res70 = model_results["residents_70plus"]  #70+ share per building

    # Helsinki results from the original (15 min, % of total population) for comparison
    _helsinki_15 = {1: 93.4, 2: 88.5, 3: 91.8, 4: 45.0, 5: 85.9, 6: 38.0, 7: 42.2, 8: 34.4}

    _lines = []
    for _, _m in MODELS.iterrows(): #8loops one per model
        _min = model_results[f"min_m{_m.model}"] #walingtimes from all building for each model in min
        _z = {"model": _m.model, "age": _m.age, "season": _m.season,
              "time": f"{_m.time}:00", "km/h": _m.kmh} ##rowwith reults
        for _g in BORDERS_MIN: #from settings 10, 15, 20 min
                #residents of buildings with walking time <= limit / all residents * 100 = %
            _z[f"Population ≤{_g} min (%)"] = round(100 * _res[_min <= _g].sum() / _res.sum(), 1)
        _z["70+ ≤15 min (%)"] = round(100 * _res70[_min <= 15].sum() / _res70.sum(), 1) # for 70++
        _z["Helsinki ≤15 min (%)"] = _helsinki_15[_m.model] #helsinki results for comparison
        _lines.append(_z) #appends
    results_table = pd.DataFrame(_lines)
    results_table
    return (results_table,)


@app.cell
def _(model_results, pd):
    # results per district (share of residents that reach open supermarkets ≤ 15 min)
    #-------------------------------------------------------------------------------------

    def _share(d, spalte): #function for share of of res in under 15min in %
        return 100 * d["residents"][d[spalte] <= 15].sum() / d["residents"].sum()

    results_districts = pd.DataFrame({ #groupby buildings per each district -- table
        "model 1 (%)": model_results.groupby("district").apply(_share, "min_m1", include_groups=False),
        "model 2 (%)": model_results.groupby("district").apply(_share, "min_m2", include_groups=False),
        "model 3 (%)": model_results.groupby("district").apply(_share, "min_m3", include_groups=False),
        "model 4 (%)": model_results.groupby("district").apply(_share, "min_m4", include_groups=False),
        "model 5 (%)": model_results.groupby("district").apply(_share, "min_m5", include_groups=False),
        "model 6 (%)": model_results.groupby("district").apply(_share, "min_m6", include_groups=False),
        "model 7 (%)": model_results.groupby("district").apply(_share, "min_m7", include_groups=False),
        "model 8 (%)": model_results.groupby("district").apply(_share, "min_m8", include_groups=False),
    }).round(0).sort_values("model 8 (%)") #worst disrticts at the beginning
    results_districts
    return


@app.cell
def _(TIMEPOINTS, model_results, np, pd):
    #sensitivity -- how much does the result depend on walkiing speeds?
    # ------------------------------------------------------------------

    _res = model_results["residents"] #res per building
    _lines = []

    for _kmh in np.round(np.arange(3.0, 6.01, 0.1), 1): ##loop over walkingspeeds
        _z = {"km/h": _kmh} #resultsrow one row per speeds
        for _k in TIMEPOINTS: #for two timepoitns
            _min = model_results[f"dist_{_k}"] / (_kmh * 1000 / 60) #walkingtime in min
            _z[f"{_k} o'clock (%)"] = round(100 * _res[_min <= 15].sum() / _res.sum(), 1) #% of residents under 15min
        _lines.append(_z)
    sensitivity = pd.DataFrame(_lines)
    sensitivity
    return (sensitivity,)


@app.cell
def _(districts, model_results, plt, shops_network):
    #maps for controlling
    #-----------------------
    _fig, _axes = plt.subplots(2, 4, figsize=(24, 12)) #figure with 2x4
    for _ax, (_nr, _time, _title) in zip(_axes.flatten(), [
            (1, "17", "Model 1: Adults, dry, 17:00"),
            (2, "17", "Model 2: Elderly, dry, 17:00"),
            (3, "17", "Model 3: Adults, winter, 17:00"),
            (4, "07", "Model 4: Adults, dry, 07:00"),
            (5, "17", "Model 5: Elderly, winter, 17:00"),
            (6, "07", "Model 6: Elderly, dry, 07:00"),
            (7, "07", "Model 7: Adults, winter, 07:00"),
            (8, "07", "Model 8: Elderly, winter, 07:00")]):
        districts.boundary.plot(ax=_ax, color="grey", linewidth=0.5) #district boundaries
        model_results.plot(ax=_ax, column=f"min_m{_nr}", cmap="viridis_r",
                            vmin=0, vmax=30, markersize=1, legend=True,
                            legend_kwds={"label": "walking time (min)", "shrink": 0.6}) #buildings as points with colour depending on time
        shops_network[shops_network[f"open_{_time}"].astype(bool)].plot(ax=_ax, color="red", markersize=8) #open supermarktes
        _ax.set_xlim(*districts.total_bounds[[0, 2]]) #boundariy for graz
        _ax.set_ylim(*districts.total_bounds[[1, 3]])
        _ax.set_title(_title)
        _ax.set_axis_off()
    plt.tight_layout()
    _fig
    return


@app.cell
def _(DATA, MODELS, model_results, results_table, sensitivity):
    ###save 
    # --------------------------
    _columns = (["building", "selection", "district", "area_m2", "residents", "residents_70plus",
                 "node", "dist_to_node_m", "dist_17", "dist_07"]
                + [f"min_m{n}" for n in MODELS["model"]] + ["geometry"])
    model_results[_columns].to_file(DATA["results_buildings"], driver="GPKG") #buildings with walking times
    results_table.to_csv(DATA["results_models"], sep=";", index=False) #results of each model as csv
    sensitivity.to_csv(DATA["sensitivity"], sep=";", index=False) #sensitivity
    print("Saved:", DATA["results_buildings"].parent)
    return


if __name__ == "__main__":
    app.run()
