import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    # ------------------------------------------------------------------
    # BIBLIOTHEKEN UND GEMEINSAME EINSTELLUNGEN
    # ------------------------------------------------------------------
    # pandas    -> Tabellen
    # geopandas -> Tabellen mit Geometrie, Projektionen, räumliche Joins
    # osmnx     -> lädt Daten aus OpenStreetMap (Wegenetz, Gebäude, Bezirksgrenzen)
    import marimo as mo

    import pandas as pd
    import geopandas as gpd
    import osmnx as ox

    from einstellungen import (CRS, DATA, WEIGHT, osm_load, check_input,
                               study_area)

    return (
        CRS,
        DATA,
        WEIGHT,
        check_input,
        gpd,
        mo,
        osm_load,
        ox,
        pd,
        study_area,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # 03 – Fußwegnetz, Bezirke und Bevölkerung

    **Eingabe:** OpenStreetMap (automatisch) und `data/raw/bezirke_bevoelkerung.csv` (Notebook 00)
    **Ausgabe** → werden von Notebook 04 gelesen:

    - `data/processed/walk_network_graz.graphml` – das Fußwegnetz
    - `data/processed/bezirke.gpkg` – die 17 Bezirke mit Einwohnern
    - `data/processed/wohngebaeude.gpkg` – Wohngebäude als Punkte mit geschätzten Einwohnern

    **Abweichung vom Paper:** Das Paper startet von den Mittelpunkten eines offiziellen
    250-m-Bevölkerungsrasters. Für Graz gibt es so ein Raster nicht frei. Wir nehmen
    deshalb **Wohngebäude aus OSM** als Startpunkte und verteilen die **Bevölkerung jedes
    Bezirks** auf seine Wohngebäude („dasymetrische Kartierung“).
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
def _(study_area):
    # ------------------------------------------------------------------
    # 1. UNTERSUCHUNGSGEBIET (Funktion aus einstellungen.py)
    # ------------------------------------------------------------------
    # graz = Stadtgrenze in Metern, graz_wgs / area_wgs = Polygone für OSM-Downloads
    graz, graz_wgs, area_wgs = study_area()
    # .area = Fläche in m² (weil Meter-Koordinaten), / 1e6 = in km² (1e6 = 1.000.000)
    # .iloc[0] = erste (und einzige) Zeile
    print(f"Area Graz: {graz.area.iloc[0] / 1e6:.1f} km²")
    return area_wgs, graz_wgs


@app.cell
def _(CRS, DATA, area_wgs, osm_load, ox):
    # ------------------------------------------------------------------
    # 2. FUSSWEGNETZ aus OpenStreetMap
    # ------------------------------------------------------------------
    # Ein Netz besteht aus KNOTEN (Kreuzungen, Wegpunkte) und KANTEN (Wegstücke).
    # Jede Kante hat das Attribut "length" = Länge in Metern -> Gewicht fürs Routing.
    #
    # network_type="walk": alle Wege, die zu Fuß begehbar sind (Gehsteige, Fußwege,
    # Wohnstraßen, Stiegen ...), ohne Autobahnen. Alle Kanten sind in BEIDE Richtungen
    # begehbar (zu Fuß gibt es keine Einbahnen) -> wichtig für das Routing in Notebook 04.
    #
    # Inseln: OSMnx behält standardmäßig nur das größte zusammenhängende Netz
    # (retain_all=False). Das Original musste ~20 Knoten von Hand löschen.
    #
    # Gebiet mit 2 km Puffer: Wege zu Supermärkten knapp hinter der Stadtgrenze.
    if DATA["network"].exists():
        G = ox.load_graphml(DATA["network"])   # schon einmal geladen -> von der Festplatte
    else:
        # graph_from_polygon macht intern: Wege aus OSM laden -> jeder OSM-Punkt wird
        # Knoten, jedes Wegstück Kante -> Zwischenpunkte, die keine Kreuzung sind,
        # entfernen (simplify) -> Länge jeder Kante in m berechnen -> Inseln entfernen.
        G = osm_load(ox.graph_from_polygon, area_wgs, network_type="walk")
        G = ox.project_graph(G, to_crs=CRS)    # Knoten-Koordinaten in Metern
        ox.save_graphml(G, DATA["network"])

    print(f"residential network: {G.number_of_nodes():,} nodes, {G.number_of_edges():,} edges")
    return


@app.cell
def _(CRS, DATA, check_input, graz_wgs, osm_load, ox, pd):

        # ------------------------------------------------------------------
        # 3. BEZIRKE + EINWOHNER
        # ------------------------------------------------------------------
        # Die 17 Grazer Bezirke sind in OSM Verwaltungsgrenzen mit admin_level = 9.
        # Wir fragen direkt nach admin_level=9 (nicht nach allen Verwaltungsgrenzen),
        # sonst würde OSMnx auch die riesigen Grenzen von Österreich und der Steiermark laden.
    _borders = osm_load(ox.features_from_polygon, graz_wgs, tags={"admin_level": "9"})
    _borders = _borders.reset_index()
        # Zwei Bedingungen mit & (UND) verknüpft, jede in eigenen Klammern:
        #  - admin_level ist "9" (in OSM ist das ein Text, keine Zahl)
        #  - die Geometrie ist eine Fläche (Polygon) und keine Linie
        # Danach nur Name und Geometrie behalten, "name" in "district" umbenennen.
    _districts_geo = _borders[
            (_borders["admin_level"] == "9")
            & _borders.geom_type.isin(["Polygon", "MultiPolygon"])
        ][["name", "geometry"]].rename(columns={"name": "district"}).to_crs(CRS)

        # Einwohner und Altersdaten aus Notebook 00 (Stadt Graz, Stand 1.1.2026)
    _csv = pd.read_csv(check_input("districts_csv", "00"), sep=";")
        # Zusammenführen über den Namen (die Namen in der CSV sind an OSM angepasst)
        # how="inner": nur Bezirke behalten, die in BEIDEN Tabellen vorkommen
    districts = _districts_geo.merge(_csv, on="district", how="inner")

        # Kontrolle: Es müssen genau 17 sein, sonst passt ein Name nicht zusammen
    assert len(districts) == 17, f"Nur {len(districts)} Bezirke zugeordnet – Namen prüfen!"
    districts.to_file(DATA["districts"], driver="GPKG")
    districts.sort_values("district_nr")
    return (districts,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Wohngebäude und Bevölkerung

    In OSM haben ~60 % der Grazer Gebäude keinen genauen Typ (`building=yes`).
    Als **Wohngebäude** zählen deshalb:

    - **dabei:** eindeutige Wohntypen (`apartments`, `house`, `detached`, `residential`, …)
    - **dabei:** `building=yes` **mit Hausnummer** und ohne Hinweis auf Geschäft/Büro/Gewerbe
    - **nicht dabei:** Garagen, Schuppen, Gewerbe, Industrie, Büros, …

    Dann wird die **Bevölkerung jedes Bezirks auf seine Wohngebäude verteilt**,
    standardmäßig proportional zur Grundfläche (`GEWICHTUNG` in `einstellungen.py`):

    $$\text{Einwohner}_\text{Gebäude} = \text{Hauptwohnsitze}_\text{Bezirk} \cdot
    \frac{\text{Fläche}_\text{Gebäude}}{\sum \text{Fläche aller Wohngebäude im Bezirk}}$$

    Ältere pro Gebäude = Einwohner × Anteil 65+ des Bezirks.
    Wir verwenden die **Hauptwohnsitze**, weil es nur für sie Altersdaten gibt.
    """)
    return


@app.cell
def _(CRS, DATA, WEIGHT, districts, gpd, graz_wgs, osm_load, ox, pd):

        # ------------------------------------------------------------------
        # 4. WOHNGEBÄUDE + BEVÖLKERUNGSVERTEILUNG
        # ------------------------------------------------------------------
        # Alle Gebäude im Stadtgebiet (OHNE Puffer: Bevölkerungszahlen gibt es nur für Graz)
    _all = osm_load(ox.features_from_polygon, graz_wgs, tags={"building": True}).reset_index()
        # Nur Flächen (manche Gebäude sind in OSM nur als Punkt eingetragen -> ohne Fläche)
    _all = _all[_all.geom_type.isin(["Polygon", "MultiPolygon"])].to_crs(CRS)

    def _sp(name):
            """Spalte oder leere Spalte, falls OSM das Tag gar nicht liefert."""
            return _all[name] if name in _all.columns else pd.Series(pd.NA, index=_all.index)

        # Gebäudetypen, die eindeutig Wohngebäude sind (OSM-Wiki: Key:building)
    _residential_types = {"apartments", "house", "detached", "residential", "semidetached_house",
                              "terrace", "bungalow", "dormitory", "farm"}
    _type = _sp("building")
    _is_residential_type = _type.isin(_residential_types)

        # building=yes mit Hausnummer, aber ohne Hinweis auf Geschäft/Büro/Gewerbe
        # Startwert: bei allen Gebäuden "keine Nutzung gefunden" (False).
        # |= heißt "ODER gleich": wird für irgendein Tag eine Angabe gefunden, wird es True.
    _use = pd.Series(False, index=_all.index)
    for _tag in ["shop", "amenity", "office", "craft", "tourism", "industrial"]:
            _use |= _sp(_tag).notna()
    _is_address = (_type == "yes") & _sp("addr:housenumber").notna() & ~_use

    _residential = _all.loc[_is_residential_type | _is_address, ["building", "geometry"]].copy()
    _residential["area_m2"] = _residential.geometry.area                # Grundfläche in m²
        # Vermerk, nach welcher Regel das Gebäude ausgewählt wurde (für die Kontrolle unten)
    _residential["selection"] = _is_residential_type[_residential.index].map(
            {True: "residential_type", False: "yes+housenumber"})
    _residential["geometry"] = _residential.geometry.representative_point()   # Gebäude -> Punkt

        # Räumlicher Join: in welchem Bezirk liegt jedes Gebäude?
        # sjoin = "spatial join": verbindet Tabellen nicht über eine Spalte, sondern über die Lage.
        #   predicate="within": ein Gebäudepunkt bekommt die Daten des Bezirks, IN dem er liegt
        #   how="inner": Gebäude, die in keinem Bezirk liegen, fallen weg
        # sjoin fügt eine Hilfsspalte "index_right" hinzu, die wir gleich wieder löschen.
    _residential = gpd.sjoin(
            _residential,
            districts[["district", "resident_pr", "age_70plus", "geometry"]],
            predicate="within", how="inner",
        ).drop(columns="index_right")

        # Gewicht pro Gebäude: Fläche, wenn WEIGHT == "area" (einstellungen.py), sonst 1
    _residential["weight"] = _residential["area_m2"] if WEIGHT == "area" else 1.0
        # groupby("district")["weight"].transform("sum"): Summe der Gewichte im Bezirk.
        # Anders als .sum() (17 Werte, einer pro Bezirk) schreibt transform die Summe
        # ZU JEDEM GEBÄUDE, damit man direkt Zeile für Zeile teilen kann:
        #   Gebäude  Bezirk  weight  _sum
        #   A        Lend    200     90000
        #   B        Lend    800     90000
    _sum = _residential.groupby("district")["weight"].transform("sum")
        # Einwohner im Gebäude = Einwohner im Bezirk × (Gewicht des Gebäudes / Summe im Bezirk)
        # -> Summe über alle Gebäude eines Bezirks ergibt wieder genau die Bezirksbevölkerung
    _residential["residents"] = _residential["resident_pr"] * _residential["weight"] / _sum

        # Ältere pro Gebäude = Einwohner im Gebäude × Anteil 70+ im Bezirk
    _residential["residents_70plus"] = (
            _residential["residents"]
            * _residential["age_70plus"]
            / _residential["resident_pr"]
        )

    residential_buildings = _residential[["building", "selection", "district", "area_m2",
                                              "residents", "residents_70plus", "geometry"]
                                             ].reset_index(drop=True)
    residential_buildings.to_file(DATA["residential_buildings"], driver="GPKG")

    print(f"OSM buildings total: {len(_all):,} -> residential buildings: {len(residential_buildings):,}")
    print(f"Distributed population: {residential_buildings['residents'].sum():,.0f}"
              f" (target: {districts['resident_pr'].sum():,})")
    print("Saved:", DATA["residential_buildings"])

        # Kontrolle: Pro Bezirk muss die Summe wieder die Bezirksbevölkerung ergeben
        # .agg(neuer_name=(spalte, funktion), ...) berechnet mehrere Kennzahlen je Bezirk.
        # Die lambda-Funktion zählt, wie viele Gebäude über die Regel "residential_type" kamen.
    residential_buildings.groupby("district").agg(
            buildings=("residents", "size"),
            of_which_residential_type=("selection", lambda s: int((s == "residential_type").sum())),
            residents=("residents", "sum"),
            residents_70plus=("residents_70plus", "sum"),
        ).round(0)
    return


if __name__ == "__main__":
    app.run()
