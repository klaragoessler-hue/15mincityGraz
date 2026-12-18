import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    # libraries
    #-------------------
    import marimo as mo
    import numpy as np #numbers 
    import pandas as pd #tables
    import geopandas as gpd #geodata
    import networkx as nx #dijkstra -- routing
    import osmnx as ox #osm data
    import matplotlib.pyplot as plt  # drawing figures
    import seaborn as sns  # statistical plots on top of matplotlib (ridge plot)

    from settings import CRS, RAW, ROOT, TIMEPOINTS, check_input

    return (
        CRS,
        RAW,
        ROOT,
        TIMEPOINTS,
        check_input,
        gpd,
        np,
        nx,
        ox,
        pd,
        plt,
        sns,
    )


@app.cell
def _(ROOT, check_input, gpd, ox, pd):
    # load results
    #------------------------

    results = gpd.read_file(check_input("results_buildings", "04"))  # one point per residential building, walking times min_m1 ... min_m8
    models = pd.read_csv(check_input("results_models", "04"), sep=";")  # result table of the 8 models
    sensitivity = pd.read_csv(check_input("sensitivity", "04"), sep=";") #sensitivity
    districts = gpd.read_file(check_input("districts", "03")) #dinstrict boundaries
    shops = gpd.read_file(check_input("supermarkets", "02")) #open supermarkets
    speeds = pd.read_csv(check_input("speeds", "01"), sep=";") #walkingspeeds
    G = ox.load_graphml(check_input("network", "03"))  # walking network

    FIGURES = ROOT / "figures"  # output folder
    FIGURES.mkdir(exist_ok=True)

    # colours of the 8 models - same as in the original script
    COLOURS = {1: "black", 2: "darkgreen", 3: "dodgerblue", 4: "darkblue",
               5: "darkmagenta", 6: "darkorange", 7: "darkslategrey", 8: "darkred"}

    # title of each model
    models["title"] = [f"Model {m}: {a}, {s}, {t}" for m, a, s, t in
                       zip(models["model"], models["age"], models["season"], models["time"])]

    print(f"{len(results):,} buildings, {len(models)} models, {len(shops)} supermarkets")
    return (
        COLOURS,
        FIGURES,
        G,
        districts,
        models,
        results,
        sensitivity,
        shops,
        speeds,
    )


@app.cell
def _(FIGURES, RAW, pd, sns):
    # figure A: ridge plot of walking speeds
    # ------------------------------------------------------------------
    _dry = pd.read_csv(RAW / "Walking_speed_measurements_EW_CH_Dry.csv", sep=";", skiprows=1, encoding="latin-1") #orifginal data
    _winter = pd.read_csv(RAW / "Walking_speed_measurements_EW_CH_Winter.csv", sep=";", skiprows=1, encoding="latin-1") #original data
    _dry["condition"] = "dry"
    _winter["condition"] = _winter["Condition"].str.strip().str.lower()  # "Compact Snow" = "compact snow"

    _all = pd.concat([_dry, _winter], ignore_index=True)  # both tables below each other
    _all = _all[_all["Age"].isin(["Adult", "Elderly"])].dropna(subset=["condition"])

    _order = ["dry", "compact snow", "2-8cm snow", "gritted ice"]
    _all["group"] = _all["Age"] + " – " + _all["condition"]  # one row of the ridge plot per group
    _groups = [f"{a} – {c}" for a in ["Adult", "Elderly"] for c in _order]

    # FacetGrid: one row per group, colour by age group
    _g = sns.FacetGrid(_all, row="group", row_order=_groups, hue="Age", aspect=8, height=0.9,
                       palette=sns.cubehelix_palette(2, rot=-.25, light=.4))
    # 1) filled density curve, 2) white outline on top (as in the original); clip = only 0-8 km/h
    _g.map(sns.kdeplot, "Speed (km/h)", bw_adjust=.5, clip=(0, 8), fill=True, alpha=1)
    _g.map(sns.kdeplot, "Speed (km/h)", bw_adjust=.5, clip=(0, 8), color="w", lw=2)
    _g.refline(y=0, linewidth=1.5, linestyle="-", color=None, clip_on=False)
    _g.set_titles("")  # delete default titles "group = ..."
    _g.set_titles("{row_name}", loc="left", fontsize=10)
    _g.set(yticks=[], ylabel="", xlim=(0, 8))
    _g.set_xlabels("Walking speed (km/h)")
    _g.despine(left=True)
    _g.figure.suptitle("A – Walking speeds by age group and road condition (Helsinki)", y=1.01)

    _g.savefig(FIGURES / "A_walking_speeds.png", dpi=200, bbox_inches="tight")
    _g.figure
    return


@app.cell
def _(COLOURS, FIGURES, models, plt, results):
    # figure B: cumulative curves, 2 x 4 panels (paper: Fig. 4)
    # ------------------------------------------------------------------
    def curve(df, time_col, pop_col):  # x = sorted walking time, y = cumulative share of population in %
        _d = df[[time_col, pop_col]].sort_values(time_col)
        return _d[time_col], _d[pop_col].cumsum() / df[pop_col].sum() * 100

    def share(df, time_col, pop_col, limit):  # % of population with walking time <= limit
        return 100 * df.loc[df[time_col] <= limit, pop_col].sum() / df[pop_col].sum()

    _fig, _axes = plt.subplots(2, 4, figsize=(20, 9), sharex=True, sharey=True)
    _x0, _y0 = curve(results, "min_m1", "residents")  # base model 1

    for _ax, (_, _m) in zip(_axes.flat, models.iterrows()):  # one panel per model
        _nr = _m["model"]
        _pop = "residents_70plus" if _m["age"] == "Elderly" else "residents"  # elderly models: 70+ (original: 65+)
        _pop_label = "70+" if _pop == "residents_70plus" else "all residents"  # text for the legend

        _ax.plot(_x0, _y0, linestyle="--", color="black", linewidth=2,
                 label="Model 1 (all residents)")  # model 1 as reference
        if _nr != 1:
            _x, _y = curve(results, f"min_m{_nr}", _pop)
            _ax.plot(_x, _y, linestyle="--", color=COLOURS[_nr], linewidth=2,
                     label=f"Model {_nr} ({_pop_label})")  # respective model

        for _g in [10, 15, 20]:  # helper lines: height and label calculated from the data
            _a = share(results, f"min_m{_nr}", _pop, _g)
            _ax.axvline(_g, 0, _a / 100, color="black", linestyle=":", linewidth=1.2)
            _ax.text(_g + 0.3, 20, f"{_a:.0f}%", style="oblique", fontsize=12, weight="bold")

        _ax.set_title(_m["title"], loc="left", fontsize=12, weight="bold")
        _ax.set_xlim(0, 30)
        _ax.set_ylim(0, 100)
        _ax.grid(alpha=0.3)
        _ax.legend(loc="lower right", fontsize=9)  # legend in each panel

    _fig.supxlabel("Walking time to the nearest open supermarket (min)", fontsize=14)
    _fig.supylabel("Share of the population (%)", fontsize=14)
    _fig.suptitle("B – Cumulative accessibility of supermarkets in Graz", fontsize=16)
    plt.tight_layout()
    _fig.savefig(FIGURES / "B_cumulative_accessibility.png", dpi=200, bbox_inches="tight")
    _fig
    return (share,)


@app.cell
def _(FIGURES, districts, models, plt, results):
    # figure C: 8 maps, one per model
    # ------------------------------------------------------------------
    from matplotlib.colors import BoundaryNorm
    from matplotlib.cm import ScalarMappable

    _limits = [0, 5, 10, 15, 20, 25, 30, 999]  # fixed classes: 0-5, 5-10, ..., 25-30, >30
    _cmap = plt.get_cmap("magma_r", len(_limits) - 1)
    _norm = BoundaryNorm(_limits, _cmap.N)

    _fig, _axes = plt.subplots(2, 4, figsize=(20, 11))
    for _ax, (_, _m) in zip(_axes.flat, models.iterrows()):
        districts.plot(ax=_ax, color="whitesmoke", edgecolor="grey", linewidth=0.5)
        results.plot(ax=_ax, column=f"min_m{_m['model']}", cmap=_cmap, norm=_norm, markersize=0.6)
        _ax.set_title(_m["title"], fontsize=12, loc="left")
        _ax.set_axis_off()

    # one common legend for all 8 maps
    _cb = _fig.colorbar(ScalarMappable(norm=_norm, cmap=_cmap), ax=_axes, orientation="horizontal",
                        fraction=0.03, pad=0.02, ticks=[2.5, 7.5, 12.5, 17.5, 22.5, 27.5, 500])
    _cb.ax.set_xticklabels(["< 5", "5–10", "10–15", "15–20", "20–25", "25–30", "> 30"])
    _cb.set_label("Walking time to the nearest open supermarket (min)")
    _fig.suptitle("C – Walking time to the nearest open supermarket per residential building", fontsize=16)
    _fig.savefig(FIGURES / "C_maps_walking_time.png", dpi=200, bbox_inches="tight")
    _fig
    return


@app.cell
def _(CRS, G, RAW, TIMEPOINTS, gpd, nx, ox, pd, shops):
    # figure D (data): reachable supermarkets from Jakominiplatz
    # ------------------------------------------------------------------
    # 1) percentiles of walking speed from the measurements
    _dry = pd.read_csv(RAW / "Walking_speed_measurements_EW_CH_Dry.csv", sep=";", skiprows=1, encoding="latin-1")
    _winter = pd.read_csv(RAW / "Walking_speed_measurements_EW_CH_Winter.csv", sep=";", skiprows=1, encoding="latin-1")
    _adult = _dry.loc[_dry["Age"] == "Adult", "Speed (km/h)"]
    _old = _winter.loc[_winter["Age"] == "Elderly", "Speed (km/h)"]
    percentiles = pd.DataFrame(
        [("Elderly, winter", int(p * 100), round(_old.quantile(p), 2)) for p in (.2, .4, .6, .8)]
        + [("Adults, dry", int(p * 100), round(_adult.quantile(p), 2)) for p in (.2, .4, .6, .8)],
        columns=["group", "percentile", "kmh"])

    # 2) starting point Jakominiplatz (47.0663 N, 15.4417 E) -> metres -> nearest network node
    START_POINT = gpd.GeoSeries.from_xy([15.4417], [47.0663], crs=4326).to_crs(CRS)
    _start_node = ox.distance.nearest_nodes(G, START_POINT.x.iloc[0], START_POINT.y.iloc[0])

    # 3) for each speed: all nodes reachable in 15 min (cutoff = max. distance = m/min x 15 min)
    _shops = shops.copy()
    _shops["node"] = ox.distance.nearest_nodes(G, shops.geometry.x, shops.geometry.y)
    _lines = []
    reached_nodes = {}
    for _, _p in percentiles.iterrows():
        _max_m = _p["kmh"] * 1000 / 60 * 15
        _reached = nx.single_source_dijkstra_path_length(G, _start_node, cutoff=_max_m, weight="length")
        reached_nodes[(_p["group"], _p["percentile"])] = set(_reached)
        _z = {"group": _p["group"], "percentile": _p["percentile"], "kmh": _p["kmh"], "range_m": round(_max_m)}
        for _k in TIMEPOINTS:  # count open supermarkets at reached nodes
            _open = _shops[_shops[f"open_{_k}"].astype(bool)]
            _z[f"supermarkets_{_k}"] = int(_open["node"].isin(_reached).sum())
        _lines.append(_z)
    service_area = pd.DataFrame(_lines)
    service_area
    return START_POINT, reached_nodes, service_area


@app.cell
def _(
    FIGURES,
    G,
    START_POINT,
    districts,
    ox,
    plt,
    reached_nodes,
    service_area,
    shops,
):
    # figure D (plot): map of the service areas + bar chart
    # ------------------------------------------------------------------
    _fig, (_ax_map, _ax_bar) = plt.subplots(1, 2, figsize=(18, 8), gridspec_kw={"width_ratios": [1.3, 1]})

    # map: reachable network nodes for the fastest and the slowest group
    _nodes = ox.graph_to_gdfs(G, edges=False)  # network nodes as points
    _cases = [(("Adults, dry", 80), "gold", "Adults dry, 80th percentile"),
              (("Elderly, winter", 20), "purple", "Elderly winter, 20th percentile")]
    _all_reached = set().union(*[reached_nodes[c] for c, _, _ in _cases])
    _extent = _nodes[_nodes.index.isin(_all_reached)].total_bounds
    districts.plot(ax=_ax_map, color="whitesmoke", edgecolor="grey", linewidth=0.5)
    for _case, _colour, _label in _cases:  # larger area first
        _nodes[_nodes.index.isin(reached_nodes[_case])].plot(ax=_ax_map, color=_colour, markersize=2, label=_label)
    shops[shops["open_17"].astype(bool)].plot(ax=_ax_map, color="red", markersize=25, marker="x",
                                              label="Supermarket (open 17:00)")
    START_POINT.plot(ax=_ax_map, color="black", markersize=80, marker="*", label="Jakominiplatz")
    _ax_map.set_xlim(_extent[0] - 300, _extent[2] + 300)  # zoom with 300 m margin
    _ax_map.set_ylim(_extent[1] - 300, _extent[3] + 300)
    _ax_map.set_axis_off()
    _ax_map.legend(loc="lower left", markerscale=3, fontsize=9)
    _ax_map.set_title("Walking network reachable in 15 min", loc="left")

    # bars: light = 17:00, dark = 07:00 (on top of each other, as in the original)
    _labels = [f"{g.split(',')[0]}\nP{p}\n{k} km/h"
               for g, p, k in zip(service_area["group"], service_area["percentile"], service_area["kmh"])]
    _x = range(len(service_area))
    _ax_bar.bar(_x, service_area["supermarkets_17"], color="#fb9a07", label="open at 17:00")
    _ax_bar.bar(_x, service_area["supermarkets_07"], color="#4b0c6b", label="open at 07:00")
    for _i, _a in enumerate(service_area["supermarkets_17"]):
        _ax_bar.text(_i, _a + 0.2, str(_a), ha="center")
    _ax_bar.set_xticks(list(_x))
    _ax_bar.set_xticklabels(_labels, fontsize=9)
    _ax_bar.set_ylabel("Supermarkets reachable in 15 min")
    _ax_bar.legend()
    _ax_bar.set_title("Reachable supermarkets per walking speed", loc="left")

    _fig.suptitle("D – 15-minute service area from Jakominiplatz", fontsize=16)
    plt.tight_layout()
    _fig.savefig(FIGURES / "D_service_areas.png", dpi=200, bbox_inches="tight")
    _fig
    return


@app.cell
def _(FIGURES, models, np, plt):
    # figure E: Graz vs. Helsinki - share of population with a supermarket within 15 min
    # ------------------------------------------------------------------
    # Helsinki values from the original script (barplotDictALL, share of TOTAL population)
    _x = np.arange(len(models))
    _w = 0.38  # bar width
    _fig, _ax = plt.subplots(figsize=(13, 6))
    _b1 = _ax.bar(_x, models["Population ≤15 min (%)"], _w, color="#e17b16")#label="Graz (early = 07:00)", 
    #_b2 = _ax.bar(_x + _w / 2, models["Helsinki ≤15 min (%)"], _w, label="Helsinki (early = 06:00)", color="#4b0c6b")
    _ax.bar_label(_b1, fmt="%.0f", fontsize=9)  # value above each bar
    #_ax.bar_label(_b2, fmt="%.0f", fontsize=9)
    _ax.set_xticks(_x)
    _ax.set_xticklabels([f"M{m}\n{a}\n{s}\n{t}" for m, a, s, t in
                         zip(models["model"], models["age"], models["season"], models["time"])], fontsize=9)
    _ax.set_ylabel("Share of the population (%)")
    _ax.set_ylim(0, 105)
    #_ax.legend()
    _ax.set_title("E – Supermarket within 15 min on foot in Graz", loc="left")
    plt.tight_layout()
    _fig.savefig(FIGURES / "E_graz_vs_helsinki.png", dpi=200, bbox_inches="tight")
    _fig
    return


@app.cell
def _(FIGURES, plt, sensitivity, speeds):
    # figure F: sensitivity - share <= 15 min depending on walking speed
    # ------------------------------------------------------------------
    _fig, _ax = plt.subplots(figsize=(10, 6))
    _ax.plot(sensitivity["km/h"], sensitivity["17 o'clock (%)"], marker="o", markersize=3, label="17:00", color="#fb9a07")
    _ax.plot(sensitivity["km/h"], sensitivity["07 o'clock (%)"], marker="o", markersize=3, label="07:00", color="#4b0c6b")
    # the 4 speeds of the models as vertical lines
    _names = {"ad_dry": "Adults dry", "old_dry": "Elderly dry", "ad_winter": "Adults winter", "old_winter": "Elderly winter"}
    for _, _s in speeds.iterrows():
        _ax.axvline(_s["kmh"], color="grey", linestyle=":")
        _ax.text(_s["kmh"], 102, _names[_s["key"]], rotation=90, va="bottom", ha="center", fontsize=8)
    _ax.set_xlabel("Assumed walking speed (km/h)")
    _ax.set_ylabel("Share of population with supermarket ≤ 15 min (%)")
    _ax.set_ylim(0, 100)
    _ax.grid(alpha=0.3)
    _ax.legend(loc="lower right")
    _ax.set_title("F – How much does the result depend on walking speed?", loc="left", pad=70)
    plt.tight_layout()
    _fig.savefig(FIGURES / "F_sensitivity.png", dpi=200, bbox_inches="tight")
    _fig
    return


@app.cell
def _(FIGURES, districts, plt, results, share):
    # figure G: accessibility per district (own addition)
    # ------------------------------------------------------------------
    # per district: share of residents with supermarket <= 15 min, model 1 and model 8
    _map = districts[["district", "geometry"]].copy()
    for _nr in (1, 8):
        _values = {d: share(df, f"min_m{_nr}", "residents", 15) for d, df in results.groupby("district")}
        _map[f"m{_nr}"] = _map["district"].map(_values)

    _fig, _axes = plt.subplots(1, 2, figsize=(16, 8))
    for _ax, _col, _title in zip(_axes, ["m1", "m8"],
                                 ["Model 1: Adults, dry, 17:00", "Model 8: Elderly, winter, 07:00"]):
        _map.plot(ax=_ax, column=_col, cmap="RdYlGn", vmin=0, vmax=100, edgecolor="white",
                  legend=True, legend_kwds={"label": "Share ≤ 15 min (%)", "shrink": 0.6})
        for _, _r in _map.iterrows():  # name and value in the middle of each district
            _p = _r.geometry.representative_point()
            _ax.annotate(f"{_r['district']}\n{_r[_col]:.0f}%", (_p.x, _p.y), ha="center", va="center", fontsize=7)
        _ax.set_title(_title, loc="left")
        _ax.set_axis_off()
    _fig.suptitle("G – Share of population with a supermarket within 15 min, by district", fontsize=16)
    plt.tight_layout()
    _fig.savefig(FIGURES / "G_districts.png", dpi=200, bbox_inches="tight")
    _fig
    return


@app.cell
def _(FIGURES, np, plt, results):
    # figure H: realistic view - under 70 with adult speed, 70+ with elderly speed (own addition)
    # ------------------------------------------------------------------
    _under70 = results["residents"] - results["residents_70plus"]  # residents younger than 70
    _over70 = results["residents_70plus"]
    _cases = [("dry\n17:00", 1, 2), ("winter\n17:00", 5, 6),
              ("dry\n07:00", 3, 4), ("winter\n07:00", 7, 8)]  # (label, adult model, elderly model)
    _young = [100 * _under70[results[f"min_m{a}"] <= 15].sum() / _under70.sum() for _, a, _e in _cases]
    _old = [100 * _over70[results[f"min_m{e}"] <= 15].sum() / _over70.sum() for _, _a, e in _cases]

    _x = np.arange(len(_cases))
    _w = 0.38  # bar width
    _fig, _ax = plt.subplots(figsize=(10, 5))
    _b1 = _ax.bar(_x - _w / 2, _young, _w, label="under 70 (adult speed, dry = 5.16 km/h, winter = 4.78 km/h)", color="#e17b16")
    _b2 = _ax.bar(_x + _w / 2, _old, _w, label="70+ (elderly speed, dry = 4.26 km/h, winter =3.98 km/h)", color="#4b0c6b")
    _ax.bar_label(_b1, fmt="%.0f", fontsize=9)  # value above each bar
    _ax.bar_label(_b2, fmt="%.0f", fontsize=9)
    _ax.set_xticks(_x)
    _ax.set_xticklabels([c[0] for c in _cases])
    _ax.set_ylabel("Share of the age group (%)")
    _ax.set_ylim(0, 105)
    _ax.legend()
    _ax.set_title("H – Open supermarket within 15 min: adults vs. elderly", loc="left")
    plt.tight_layout()
    _fig.savefig(FIGURES / "H_age_groups.png", dpi=200, bbox_inches="tight")
    _fig
    return


@app.cell
def _(FIGURES):
    # overview: which files are now in figures/?
    sorted(p.name for p in FIGURES.glob("*.png"))
    return


if __name__ == "__main__":
    app.run()
