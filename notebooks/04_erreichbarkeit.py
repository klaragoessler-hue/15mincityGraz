import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    # ------------------------------------------------------------------
    # BIBLIOTHEKEN UND GEMEINSAME EINSTELLUNGEN
    # ------------------------------------------------------------------
    # numpy     -> Zahlenreihen (z. B. Geschwindigkeiten 3,0 ... 6,0 km/h)
    # pandas    -> Tabellen
    # geopandas -> Geodaten lesen/schreiben
    # networkx  -> Graphen-Algorithmen, hier: kürzeste Wege (Dijkstra)
    # osmnx     -> Netz laden, nächsten Netzknoten finden
    import marimo as mo

    import numpy as np
    import pandas as pd
    import geopandas as gpd
    import networkx as nx
    import osmnx as ox
    import matplotlib.pyplot as plt

    from einstellungen import DATA, BORDERS_MIN, TIMEPOINTS, check_input

    return (
        BORDERS_MIN,
        DATA,
        TIMEPOINTS,
        check_input,
        gpd,
        mo,
        np,
        nx,
        ox,
        pd,
        plt,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # 04 – Erreichbarkeit: Gehzeit zum nächsten offenen Supermarkt

    **Eingabe** (aus den Notebooks 01–03):

    | Datei | von |
    |---|---|
    | `speeds.csv` – die 4 Gehgeschwindigkeiten | 01 |
    | `supermaerkte.gpkg` – Supermärkte mit `offen_17`, `offen_07` | 02 |
    | `walk_network_graz.graphml` – Fußwegnetz | 03 |
    | `wohngebaeude.gpkg` – Wohngebäude mit Einwohnern | 03 |
    | `bezirke.gpkg` – Bezirksgrenzen (nur für die Karte) | 03 |

    **Ausgabe** → für Notebook 05 (Abbildungen) und den Bericht:
    `ergebnis_gebaeude.gpkg`, `ergebnis_modelle.csv`, `sensitivitaet.csv`

    **Ablauf**
    1. Eingaben laden
    2. Gebäude und Supermärkte ans Wegenetz anhängen
    3. Routing: Distanz von jedem Wohngebäude zum nächsten offenen Supermarkt
    4. Gehzeiten für die 8 Modelle
    5. Ergebnis: Anteil der Bevölkerung mit Supermarkt in 10 / 15 / 20 min
    6. Sensitivitätsanalyse über die Gehgeschwindigkeit
    7. Kontrollkarte
    8. Speichern
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## So liest du dieses Notebook (marimo-Grundlagen)

    - **Zellen:** Jede Zelle ist eine kleine Python-Funktion `def _(...)`.
      In den Klammern stehen die Variablen, die die Zelle **von anderen Zellen braucht**.
      Mit `return (...)` am Ende gibt sie Variablen **an andere Zellen weiter**.
      Daraus erkennt marimo selbst, in welcher Reihenfolge die Zellen laufen müssen.
    - **Reaktiv:** Ändert man eine Zelle, rechnet marimo automatisch alle Zellen neu,
      die davon abhängen (anders als Jupyter, wo man selbst in der richtigen Reihenfolge ausführt).
    - **Unterstrich `_name`:** Variablen mit `_` am Anfang gelten **nur in ihrer Zelle**.
      So können mehrere Zellen z. B. `_k` oder `_zeilen` verwenden, ohne sich zu stören.
      Ohne `_` darf ein Variablenname nur in **einer einzigen** Zelle festgelegt werden.
    - **`.copy()`:** Eine Zelle soll Daten einer anderen Zelle nicht verändern
      (marimo bemerkt solche Änderungen nicht und rechnet sonst nicht richtig neu).
      Deshalb wird zuerst kopiert und dann die Kopie verändert.
    - **Anzeige:** Steht in der letzten Zeile einer Zelle nur ein Name (z. B. eine Tabelle),
      zeigt marimo sie unter der Zelle an. Ausgaben von `print(...)` erscheinen ebenfalls dort.
    - **`f"..."`-Texte:** In einem f-String wird `{x}` durch den Wert von `x` ersetzt.
      `{x:,}` setzt Tausendertrennzeichen, `{x:.1f}` eine Nachkommastelle, `{x:.1%}` Prozent.
    - **Als Skript:** `uv run python notebooks/<datei>.py` führt alle Zellen nacheinander aus.
    """)
    return


@app.cell
def _(check_input, gpd, ox, pd):
    # ------------------------------------------------------------------
    # 1. EINGABEN LADEN (bricht verständlich ab, falls ein Notebook noch nicht lief)
    # ------------------------------------------------------------------
    _speeds = pd.read_csv(check_input("speeds", "01"), sep=";")
    # zip verbindet zwei Spalten paarweise, dict macht daraus {"erw_trocken": 5.16, ...}
    SPEEDS_KMH = dict(zip(_speeds["key"], _speeds["kmh"]))

    shops = gpd.read_file(check_input("supermarkets", "02"))
    G = ox.load_graphml(check_input("network", "03"))
    residential_buildings = gpd.read_file(check_input("residential_buildings", "03"))
    districts = gpd.read_file(check_input("districts", "03"))

    print("Speeds (km/h):", SPEEDS_KMH)
    print(f"Supermarkets: {len(shops)}, Residential buildings: {len(residential_buildings):,},"
          f" Network: {G.number_of_nodes():,} nodes")
    return G, SPEEDS_KMH, districts, residential_buildings, shops


@app.cell
def _(G, ox, residential_buildings, shops):
    # ------------------------------------------------------------------
    # 2. ANS WEGENETZ ANHÄNGEN ("snapping")
    # ------------------------------------------------------------------
    # Routing geht nur von Knoten zu Knoten. Jedes Gebäude und jeder Supermarkt
    # bekommt deshalb den NÄCHSTGELEGENEN Netzknoten (Luftlinie).
    # return_dist=True liefert zusätzlich, wie weit dieser Knoten entfernt ist.
    # (Entspricht nearestNodeID() im Original. Funktioniert, weil Netz und Punkte
    #  im selben Koordinatensystem sind, EPSG:32633.)
    buildings_network = residential_buildings.copy()
    _n, _d = ox.distance.nearest_nodes(
        G, buildings_network.geometry.x, buildings_network.geometry.y, return_dist=True
    )
    # nearest_nodes gibt zwei Listen zurück: Knoten-IDs (_n) und Abstände (_d).
    # Beide werden in einem Schritt als neue Spalten gespeichert.
    buildings_network["node"], buildings_network["snap_m"] = _n, _d

    shops_network = shops.copy()
    _n, _d = ox.distance.nearest_nodes(
        G, shops_network.geometry.x, shops_network.geometry.y, return_dist=True
    )
    shops_network["node"], shops_network["snap_m"] = _n, _d

    # Wie im Paper wird der Weg vom Gebäude bis zum Knoten NICHT zur Distanz addiert.
    # Zur Einordnung: Wie groß ist dieser Fehler typischerweise?
    print(f"Distance to nearest building -> nodes: median {buildings_network.snap_m.median():.0f} m,"
          # quantile(.95) = 95 % der Gebäude liegen näher als dieser Wert
          f" 95 % under {buildings_network.snap_m.quantile(.95):.0f} m")
    print(f"Distance to nearest shop -> nodes: median {shops_network.snap_m.median():.0f} m")
    return buildings_network, shops_network


@app.cell
def _(mo):
    mo.md(r"""
    ## Routing – das Herzstück

    **Original:** Pandana berechnet die Weglänge für **jede Kombination**
    Startpunkt × Supermarkt (in Helsinki ~5 Mio. Routen) und nimmt dann pro Startpunkt
    das Minimum.

    **Wir:** Ein **Multi-Source-Dijkstra**. Der Algorithmus startet **gleichzeitig von
    allen offenen Supermärkten** und breitet sich im Netz aus. Jeder Knoten wird genau
    einmal erreicht, und zwar vom nächstgelegenen Supermarkt aus. Ergebnis: für jeden
    Knoten die Distanz zum nächsten offenen Supermarkt – in **einem** Durchlauf.

    Das liefert dasselbe wie das Original, weil Fußwege in beide Richtungen begehbar sind
    (Weg Supermarkt → Gebäude = Weg Gebäude → Supermarkt).
    """)
    return


@app.cell
def _(G, TIMEPOINTS, buildings_network, nx, shops_network):
    # ------------------------------------------------------------------
    # 3. ROUTING: Distanz jedes Wohngebäudes zum nächsten OFFENEN Supermarkt
    # ------------------------------------------------------------------
    routing = buildings_network.copy()
    for _k in TIMEPOINTS:
        # Startknoten = alle Supermärkte, die zu diesem Zeitpunkt offen sind.
        # set(...) entfernt doppelte Knoten (entspricht getUniqueNodes() im Original).
        # True/False-Spalte aus Notebook 02 (astype(bool) zur Sicherheit nach dem Einlesen)
        _open = shops_network[f"open_{_k}"].astype(bool)
        _sources = set(shops_network.loc[_open, "node"])

        # Dictionary {Knoten: Distanz in m} für alle erreichbaren Knoten
        # So arbeitet Dijkstra: Er startet bei den Quellen (Distanz 0) und nimmt immer
        # den noch nicht fertigen Knoten mit der kleinsten bekannten Distanz. Von dort
        # prüft er alle Nachbarn: Ist der Weg über diesen Knoten kürzer als bisher
        # bekannt, wird die Distanz verbessert. Weil immer der nächste Knoten zuerst
        # drankommt, ist jede Distanz endgültig, sobald ein Knoten fertig ist.
        # weight="length": Kantenlänge in Metern als Kosten.
        _dist = nx.multi_source_dijkstra_path_length(G, _sources, weight="length")

        # Jedes Gebäude bekommt die Distanz seines Knotens.
        # Nicht erreichbare Knoten fehlen im Dictionary -> NaN
        # .map(dictionary): Für jedes Gebäude wird seine Knoten-ID im Dictionary
        # nachgeschlagen und durch die Distanz ersetzt:  Knoten 4711 -> 635.2 (m)
        routing[f"dist_{_k}"] = routing["node"].map(_dist)
        print(f"{_k} o'clock: {int(_open.sum())} open supermarkets,"
              f" median-distance {routing[f'dist_{_k}'].median():.0f} m,"
              f" not reachable: {routing[f'dist_{_k}'].isna().sum()} buildings")
    return (routing,)


@app.cell
def _(SPEEDS_KMH, pd, routing):
    # ------------------------------------------------------------------
    # 4. DIE 8 MODELLE: Gehzeit = Distanz / Geschwindigkeit
    # ------------------------------------------------------------------
    # Nummerierung wie im Paper (Fig. 2 / Fig. 4). "07" steht für früh morgens
    # (im Paper 06:00, für Graz 07:00 – siehe einstellungen.py).
    MODELS = pd.DataFrame([
        # nr, Alter,        Saison,    Zeit, Schlüssel der Geschwindigkeit
        (1, "Adults", "dry", "17", "ad_dry"),
        (2, "Elderly", "dry", "17", "old_dry"),
        (3, "Adults", "winter", "17", "ad_winter"),
        (4, "Adults", "dry", "07", "ad_dry"),
        (5, "Elderly", "winter", "17", "old_winter"),
        (6, "Elderly", "dry", "07", "old_dry"),
        (7, "Adults", "winter", "07", "ad_winter"),
        (8, "Elderly", "winter", "07", "old_winter"),
    ], columns=["model", "age", "season", "time", "speed"])
    # Zu jedem Modell die passende Geschwindigkeit aus Notebook 01 nachschlagen
    MODELS["kmh"] = MODELS["speed"].map(SPEEDS_KMH)

    model_results = routing.copy()
    # iterrows() geht die Tabelle Zeile für Zeile durch. Pro Zeile kommt (Index, Zeile)
    # zurück; den Index brauchen wir nicht -> "_". _m.kmh = Wert der Spalte "kmh".
    for _, _m in MODELS.iterrows():
        _m_per_min = _m.kmh * 1000 / 60          # km/h -> Meter pro Minute
        model_results[f"min_m{_m.model}"] = model_results[f"dist_{_m.time}"] / _m_per_min
    MODELS
    return MODELS, model_results


@app.cell
def _(BORDERS_MIN, MODELS, model_results, pd):
    # ------------------------------------------------------------------
    # 5. ERGEBNIS: Welcher Anteil erreicht in 10 / 15 / 20 min einen Supermarkt?
    # ------------------------------------------------------------------
    # Zwei Bezugsgrößen:
    #  - "Bevölkerung": alle Einwohner. So hat das Original tatsächlich gerechnet
    #    (Szenario: "wenn ALLE so gehen würden wie die Gruppe im Modell").
    #  - "65+": nur die über 65-Jährigen. So formuliert es das Abstract des Papers.
    # Nicht erreichbare Gebäude (NaN) zählen als "nicht erreicht".
    _res = model_results["residents"]
    _res70 = model_results["residents_70plus"]

    # Helsinki-Werte aus dem Original (15 min, Anteil der Gesamtbevölkerung)
    _helsinki_15 = {1: 93.4, 2: 88.5, 3: 91.8, 4: 45.0, 5: 85.9, 6: 38.0, 7: 42.2, 8: 34.4}

    _lines = []
    for _, _m in MODELS.iterrows():
        _min = model_results[f"min_m{_m.model}"]
        _z = {"model": _m.model, "age": _m.age, "season": _m.season,
              "time": f"{_m.time}:00", "km/h": _m.kmh}
        for _g in BORDERS_MIN:
            # _ew[_min <= _g]: Einwohner nur der Gebäude mit Gehzeit ≤ Grenze;
            # .sum() / _ew.sum() = Anteil an allen Einwohnern; × 100 = Prozent.
            # Gebäude ohne Distanz (NaN) sind bei "<=" automatisch False.
            _z[f"Population ≤{_g} min (%)"] = round(100 * _res[_min <= _g].sum() / _res.sum(), 1)
        _z["70+ ≤15 min (%)"] = round(100 * _res70[_min <= 15].sum() / _res70.sum(), 1)
        _z["Helsinki ≤15 min (%)"] = _helsinki_15[_m.model]
        _lines.append(_z)
    results_table = pd.DataFrame(_lines)
    results_table
    return (results_table,)


@app.cell
def _(model_results, pd):
    # Ergebnis pro Bezirk (Anteil der Bevölkerung mit Supermarkt in ≤ 15 min)
    # -> zeigt, WO in Graz die Versorgung schlecht ist
    # Hilfsfunktion: Anteil der Einwohner mit Gehzeit ≤ 15 min in einer Teil-Tabelle d
    def _share(d, spalte):
        return 100 * d["residents"][d[spalte] <= 15].sum() / d["residents"].sum()

    # groupby("bezirk").apply(_proportion, "min_m1"): teilt die Gebäude nach Bezirk auf und
    # ruft _proportion(teiltabelle, "min_m1") für jeden Bezirk auf -> ein Wert je Bezirk.
    # include_groups=False: die Bezirksspalte selbst nicht an die Funktion mitgeben.
    results_districts = pd.DataFrame({
        "model 1 (%)": model_results.groupby("district").apply(_share, "min_m1", include_groups=False),
        "model 2 (%)": model_results.groupby("district").apply(_share, "min_m2", include_groups=False),
        "model 3 (%)": model_results.groupby("district").apply(_share, "min_m3", include_groups=False),
        "model 4 (%)": model_results.groupby("district").apply(_share, "min_m4", include_groups=False),
        "model 5 (%)": model_results.groupby("district").apply(_share, "min_m5", include_groups=False),
        "model 6 (%)": model_results.groupby("district").apply(_share, "min_m6", include_groups=False),
        "model 7 (%)": model_results.groupby("district").apply(_share, "min_m7", include_groups=False),
        "model 8 (%)": model_results.groupby("district").apply(_share, "min_m8", include_groups=False),
    }).round(0).sort_values("model 8 (%)")
    results_districts
    return


@app.cell
def _(TIMEPOINTS, model_results, np, pd):
    # ------------------------------------------------------------------
    # 6. SENSITIVITÄTSANALYSE: Wie stark hängt das Ergebnis von der Gehgeschwindigkeit ab?
    # ------------------------------------------------------------------
    # Entspricht der Idee von calculateWalkingTimes() im Original (3,0–7,0 km/h),
    # aber wir berechnen direkt das Hauptergebnis: Anteil der Bevölkerung ≤ 15 min.
    _res = model_results["residents"]
    _lines = []
    # np.arange(3.0, 6.01, 0.1) = 3.0, 3.1, ..., 6.0 (Ende 6.01, damit 6.0 dabei ist);
    # np.round(..., 1) entfernt Rundungsfehler wie 3.3000000000000003
    for _kmh in np.round(np.arange(3.0, 6.01, 0.1), 1):
        _z = {"km/h": _kmh}
        for _k in TIMEPOINTS:
            _min = model_results[f"dist_{_k}"] / (_kmh * 1000 / 60)
            _z[f"{_k} o'clock (%)"] = round(100 * _res[_min <= 15].sum() / _res.sum(), 1)
        _lines.append(_z)
    sensitivity = pd.DataFrame(_lines)
    sensitivity
    return (sensitivity,)


@app.cell
def _(districts, model_results, plt, shops_network):
    # ------------------------------------------------------------------
    # 7. KONTROLLKARTE (keine fertige Abbildung, nur zum Prüfen!)
    # ------------------------------------------------------------------
    # Alle 8 Modelle. Farbe = Gehzeit zum nächsten offenen Supermarkt, bei 30 min abgeschnitten.
    # Rote Punkte = zu diesem Zeitpunkt offene Supermärkte.
    # plt.subplots(2, 4): 2 Zeilen × 4 Spalten = 8 Karten
    # .flatten() macht aus der 2×4-Anordnung eine einfache Liste mit 8 Karten
    _fig, _axes = plt.subplots(2, 4, figsize=(24, 12))
    for _ax, (_nr, _time, _title) in zip(_axes.flatten(), [
            (1, "17", "Model 1: Adults, dry, 17:00"),
            (2, "17", "Model 2: Elderly, dry, 17:00"),
            (3, "17", "Model 3: Adults, winter, 17:00"),
            (4, "07", "Model 4: Adults, dry, 07:00"),
            (5, "17", "Model 5: Elderly, winter, 17:00"),
            (6, "07", "Model 6: Elderly, dry, 07:00"),
            (7, "07", "Model 7: Adults, winter, 07:00"),
            (8, "07", "Model 8: Elderly, winter, 07:00")]):
        districts.boundary.plot(ax=_ax, color="grey", linewidth=0.5)
        model_results.plot(ax=_ax, column=f"min_m{_nr}", cmap="viridis_r",
                            vmin=0, vmax=30, markersize=1, legend=True,
                            legend_kwds={"label": "walking time (min)", "shrink": 0.6})
        shops_network[shops_network[f"open_{_time}"].astype(bool)].plot(ax=_ax, color="red", markersize=8)
        # Kartenausschnitt auf Graz begrenzen
        _ax.set_xlim(*districts.total_bounds[[0, 2]])
        _ax.set_ylim(*districts.total_bounds[[1, 3]])
        _ax.set_title(_title)
        _ax.set_axis_off()
    plt.tight_layout()
    _fig
    return


@app.cell
def _(DATA, MODELS, model_results, results_table, sensitivity):
    # ------------------------------------------------------------------
    # 8. SPEICHERN -> Grundlage für Notebook 05 (Abbildungen) und den Bericht
    # ------------------------------------------------------------------
    # Liste der Spalten zum Speichern: feste Spalten + min_m1 ... min_m8 + Geometrie
    _columns = (["building", "selection", "district", "area_m2", "residents", "residents_70plus",
                 "node", "snap_m", "dist_17", "dist_07"]
                + [f"min_m{n}" for n in MODELS["model"]] + ["geometry"])
    model_results[_columns].to_file(DATA["results_buildings"], driver="GPKG")
    results_table.to_csv(DATA["results_models"], sep=";", index=False)
    sensitivity.to_csv(DATA["sensitivity"], sep=";", index=False)
    print("Saved:", DATA["results_buildings"].parent)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## Abweichungen vom Original (für den Methodenteil)

    | Original (Helsinki) | Hier (Graz) | Grund |
    |---|---|---|
    | 250-m-Bevölkerungsraster | Wohngebäude aus OSM + Bezirksbevölkerung (dasymetrisch) | kein freies Raster für Graz |
    | 06:00 und 17:00 | 07:00 und 17:00 (Di, 10.11.2026) | in Österreich um 6 Uhr fast alles zu |
    | Öffnungszeiten: undokumentiert | OSM `opening_hours`, Parameter für fehlende Angaben | eigener, nachvollziehbarer Schritt |
    | Pandana, alle Start-Ziel-Paare | NetworkX, Multi-Source-Dijkstra | einfacher, gleiches Ergebnis |
    | Netz-Inseln von Hand gelöscht | größte Netzkomponente (OSMnx) | reproduzierbar |
    | Winter: 4,81 / 3,89 km/h (fest im Code) | selbst berechnet, 3 Zustände vereinheitlicht | Fehler im Original (Notebook 01) |
    | Prozentwerte händisch eingetippt | berechnet | Reproduzierbarkeit |

    ## Offene Entscheidungen für die Gruppe (in `einstellungen.py`)
    - `OH_FEHLT_ALS_OFFEN`: Supermärkte ohne Öffnungszeiten – offen oder geschlossen?
    - `GEWICHTUNG`: Bevölkerung nach Fläche oder gleichmäßig verteilen?
    - Ausschlussregeln bei den Supermärkten (Notebook 02, Tabelle „entfernt“ prüfen)
    - Weg vom Gebäude zum Netzknoten (`snap_m`) addieren? Das Paper tut es nicht.
    """)
    return


if __name__ == "__main__":
    app.run()
