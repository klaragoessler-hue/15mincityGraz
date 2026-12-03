import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    # ------------------------------------------------------------------
    # BIBLIOTHEKEN UND GEMEINSAME EINSTELLUNGEN
    # ------------------------------------------------------------------
    # pandas    -> Tabellen
    # osmnx     -> lädt Daten aus OpenStreetMap
    # humanized_opening_hours -> liest das OSM-Tag "opening_hours" und sagt,
    #                            ob ein Geschäft zu einem Zeitpunkt offen ist
    import marimo as mo
    import warnings

    import pandas as pd
    import osmnx as ox

    # Das Öffnungszeiten-Paket ist älter und gibt beim Import harmlose
    # "SyntaxWarning"s aus -> ausblenden, damit die Ausgabe sauber bleibt.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        import humanized_opening_hours as hoh

    from einstellungen import (CRS, DATA, WH_MISSES_AS_OPEN, TIMEPOINTS,
                               osm_load, study_area)

    return (
        CRS,
        DATA,
        TIMEPOINTS,
        WH_MISSES_AS_OPEN,
        hoh,
        mo,
        osm_load,
        ox,
        pd,
        study_area,
    )


@app.cell
def _(mo):
    mo.md(r"""
    # 02 – Supermärkte und Öffnungszeiten

    **Eingabe:** OpenStreetMap (wird automatisch geladen)
    **Ausgabe:** `data/processed/supermaerkte.gpkg` → wird von Notebook 04 gelesen

    **Wie im Paper:** OSM-Tags `shop=supermarket` und `shop=convenience`, **ohne Kioske**,
    groß und klein werden nicht unterschieden. Gebiet: Graz **+ 2 km Puffer**, damit
    Supermärkte knapp hinter der Stadtgrenze mitzählen.

    **Zusätzliche Bereinigung** (eigene Entscheidung, im Bericht nennen):
    Drogerien (dm, BIPA, Müller) und Imbisse, die in OSM fälschlich als Supermarkt bzw.
    Nahversorger eingetragen sind, fliegen raus. Die entfernten Einträge werden unten
    angezeigt, damit ihr sie kontrollieren könnt.

    **Öffnungszeiten** kommen aus dem OSM-Tag `opening_hours`, z. B.
    `Mo-Fr 07:00-19:15; Sa 07:15-18:00`. Für jeden Zeitpunkt aus `einstellungen.py`
    bekommt jedes Geschäft eine Spalte `offen_17`, `offen_07` (True/False).
    **Dieser Schritt fehlt im Originalcode komplett** – dort werden fertige Dateien
    „5pm“ und „6am“ eingelesen, ohne dass dokumentiert ist, wie sie entstanden sind.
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
def _(CRS, osm_load, ox, study_area):
    # ------------------------------------------------------------------
    # 1. SUPERMÄRKTE LADEN
    # ------------------------------------------------------------------
    # Die Funktion gibt 3 Werte zurück; wir brauchen hier nur das Gebiet mit Puffer.
    # Die anderen beiden bekommen einen _ -> gelten nur in dieser Zelle.
    _graz, _graz_wgs, area_wgs = study_area()

    # features_from_polygon holt alle OSM-Objekte mit diesen Tags im Gebiet.
    # Ergebnis: Punkte (Geschäft als Punkt eingetragen) UND Polygone (als Gebäude).
    _raw = osm_load(
        ox.features_from_polygon, area_wgs, tags={"shop": ["supermarket", "convenience"]}
    )
    # reset_index(): OSMnx liefert (element, id) als Index, z. B. ("node", 12345).
    #   Danach sind das normale Spalten "element" und "id".
    # to_crs(CRS): von Längen-/Breitengrad in Meter-Koordinaten umrechnen
    shops_raw = _raw.reset_index().to_crs(CRS)

    # Polygone -> ein Punkt im Inneren. representative_point() liegt garantiert IN der
    # Fläche (anders als der Schwerpunkt "centroid" bei z. B. L-förmigen Gebäuden).
    shops_raw["geometry"] = shops_raw.geometry.representative_point()
    print(f"loaded: {len(shops_raw)} shops")
    return (shops_raw,)


@app.cell
def _(pd, shops_raw):
    # ------------------------------------------------------------------
    # 2. BEREINIGEN
    # ------------------------------------------------------------------
    def _column(df, name):
        """Returns the column, or an empty one if OSM does not provide it."""
        return df[name] if name in df.columns else pd.Series(pd.NA, index=df.index)

    # Name und Marke zu einem kleingeschriebenen Text zusammenfügen, damit die Suche
    # unten Groß-/Kleinschreibung ignoriert. fillna("") ersetzt fehlende Werte durch "".
    _name = _column(shops_raw, "name").fillna("").astype(str)
    _brand = _column(shops_raw, "brand").fillna("").astype(str)
    _text = (_name + " " + _brand).str.lower()

    # Ausschlussregeln (bei Bedarf erweitern!)
    # str.contains(muster) = enthält der Text das Muster? -> True/False je Geschäft
    # \b = Wortgrenze: findet "dm" als eigenes Wort, aber nicht in "Admiral"
    # (?:a|b|c) = a oder b oder c
    _drugstore = _text.str.contains(r"\b(?:dm|bipa|müller)\b", regex=True)
    _kiosk = _text.str.contains(r"kiosk|trafik", regex=True)
    # Imbisse haben oft zusätzlich ein amenity- oder cuisine-Tag (z. B. fast_food, kebab)
    _imbiss = _column(shops_raw, "amenity").notna() | _column(shops_raw, "cuisine").notna()
    # | = ODER (je Zeile): raus, wenn mindestens eine Regel zutrifft
    _raus = _drugstore | _kiosk | _imbiss

    shops_removed = shops_raw.loc[_raus, ["name", "brand", "shop"]].copy()
    # ~ = NICHT: alle Zeilen, die NICHT rausfliegen
    shops_cleaned = shops_raw.loc[~_raus].copy()
    print(f"Removed: {len(shops_removed)}, remaining: {len(shops_cleaned)} shops")

    # Kontrolle: Welche Einträge wurden entfernt? Passt das?
    shops_removed
    return (shops_cleaned,)


@app.cell
def _(TIMEPOINTS, WH_MISSES_AS_OPEN, hoh, pd, shops_cleaned):
    # ------------------------------------------------------------------
    # 3. ÖFFNUNGSZEITEN AUSWERTEN
    # ------------------------------------------------------------------
    def is_open(oh_text, timepoint):
        """True/False: open at the time point? None: no or unreadable opening hours."""
        if not isinstance(oh_text, str) or not oh_text.strip():
            return None
        # try/except: Falls das Lesen fehlschlägt (Tippfehler im OSM-Tag), stürzt das
        # Notebook nicht ab, sondern es geht im except-Teil weiter.
        try:
            return bool(hoh.OHParser(oh_text).is_open(timepoint))
        except Exception:      # unlesbares Format in OSM
            return None

    shops = shops_cleaned.copy()
    _oh = shops["opening_hours"] if "opening_hours" in shops else pd.Series(None, index=shops.index)
    _stat = []
    for _k, _time in TIMEPOINTS.items():
        # .apply(funktion) ruft die Funktion für JEDES Geschäft einzeln auf.
        # lambda t, z=_time: is_open(t, z) ist eine Mini-Funktion ohne Namen:
        #   t = Öffnungszeiten-Text des jeweiligen Geschäfts,
        #   z=_time legt den Zeitpunkt fest ("z=" sorgt dafür, dass jede Runde der
        #   Schleife ihren eigenen Zeitpunkt verwendet).
        # Ergebnis: eine Spalte mit True / False / None je Geschäft.
        _values = _oh.apply(lambda t, z=_time: is_open(t, z))
        _unknown = _values.isna()
        # fehlende Angaben je nach Einstellung als offen oder geschlossen werten
        # where(bedingung, ersatz): behält den Wert, wo die Bedingung True ist,
        # sonst wird er durch den Ersatz ersetzt -> unbekannte werden False oder True.
        shops[f"open_{_k}"] = _values.where(~_unknown, WH_MISSES_AS_OPEN).astype(bool)
        _stat.append({
            "Timepoint": _time.strftime("%a %d.%m. %H:%M"),
            # (== True).sum() zählt die True-Werte. "noqa" sagt dem Prüfprogramm, dass
            # "== True" hier Absicht ist (None soll NICHT mitgezählt werden).
            "open": int((_values == True).sum()),          # noqa: E712
            "closed": int((_values == False).sum()),   # noqa: E712
            "unknown": int(_unknown.sum()),
            "used as target": int(shops[f"open_{_k}"].sum()),
        })
    opening_statistics = pd.DataFrame(_stat)
    opening_statistics
    return (shops,)


@app.cell
def _(shops):
    # Kontrolle: Supermärkte OHNE Öffnungszeiten (gelten je nach Einstellung als zu/offen).
    # Stichproben mit Google Maps / Website der Kette vergleichen!
    # .loc[zeilen, spalten]: Zeilen ohne Öffnungszeiten (.isna() = fehlt), nur 3 Spalten
    shops.loc[shops["opening_hours"].isna(), ["name", "brand", "shop"]]
    return


@app.cell
def _(DATA, TIMEPOINTS, shops):
    # ------------------------------------------------------------------
    # 4. SPEICHERN -> Eingabe für Notebook 04
    # ------------------------------------------------------------------
    # Nur die benötigten Spalten (OSM liefert sonst hunderte Tag-Spalten, teils mit
    # Listen, die sich nicht als GeoPackage speichern lassen).
    # "List Comprehension": nimm nur die Spalten aus der Liste, die es wirklich gibt
    _columns = [c for c in ["id", "name", "brand", "shop", "opening_hours"] if c in shops]
    _columns += [f"open_{k}" for k in TIMEPOINTS] + ["geometry"]
    # to_file(..., driver="GPKG") speichert als GeoPackage (Geodatenformat, z. B. für QGIS)
    shops[_columns].to_file(DATA["supermarkets"], driver="GPKG")
    print("Gespeichert:", DATA["supermarkets"])
    return


if __name__ == "__main__":
    app.run()
