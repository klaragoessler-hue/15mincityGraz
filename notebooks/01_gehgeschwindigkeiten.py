import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    # ------------------------------------------------------------------
    # BIBLIOTHEKEN UND GEMEINSAME EINSTELLUNGEN
    # ------------------------------------------------------------------
    # urllib -> Dateien aus dem Internet herunterladen
    # pandas -> Tabellen
    # einstellungen.py (im selben Ordner) -> Pfade und Dateinamen für alle Notebooks
    import marimo as mo
    import urllib.request

    import pandas as pd

    from einstellungen import DATA, RAW, SPEED_URL
    #öffnet unser git repository
    return DATA, RAW, SPEED_URL, mo, pd, urllib


@app.cell
def _(mo):
    mo.md(r"""
    # 01 – Gehgeschwindigkeiten

    **Eingabe:** Messdaten der Autor:innen (GitHub, wird automatisch geladen)
    **Ausgabe:** `data/processed/speeds.csv` → wird von Notebook 04 gelesen

    Die Autor:innen haben in Helsinki mit der Stoppuhr gemessen, wie lange Passant:innen
    für 20 m brauchen – bei trockenen Bedingungen und bei drei Winterzuständen
    (festgetretener Schnee, 2–8 cm Schnee, gestreutes Eis). Die Altersgruppe wurde nach
    Aussehen geschätzt. Diese **Rohdaten liegen im Original-Repo** – wir rechnen die
    Werte selbst nach, statt sie aus dem Paper abzuschreiben.

    **Regeln (wie im Paper):**
    - Nur die Gruppen **Adult** und **Elderly** („Young adult“ und „Kid“ fallen raus).
    - **Winterwert** = Mittelwert der **3 Winterzustände**: zuerst der Mittelwert pro
      Zustand, dann der Mittelwert dieser drei Werte.

    **Fund für die Kritik:** In der Winter-CSV steht ein Zustand einmal als
    „Compact snow“ und einmal als „Compact **S**now“. Python behandelt das als zwei
    verschiedene Kategorien – man bekommt **4 statt 3** Zustände. Die Tabelle unten zeigt,
    dass sich die im Originalcode fest eingetippten Winterwerte (4810 und 3890 m/h)
    genau so erklären lassen.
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
def _(RAW, SPEED_URL, pd, urllib):
    # ------------------------------------------------------------------
    # 1. MESSDATEN LADEN
    # ------------------------------------------------------------------
    # Beim ersten Lauf von GitHub herunterladen und in data/raw/ speichern,
    # danach nur noch die lokale Datei lesen.
    # Dictionary {"Dry": Tabelle, "Winter": Tabelle}
    measurement_raw = {}
    for _name in ["Dry", "Winter"]:
        _f = RAW / f"Walking_speed_measurements_EW_CH_{_name}.csv"
        if not _f.exists():
            # urlretrieve(adresse, ziel) lädt die Datei und speichert sie unter _f
            urllib.request.urlretrieve(SPEED_URL + _f.name, _f)
        # skiprows=1: In Zeile 1 steht nur ein Titel, die Spaltennamen erst in Zeile 2.
        # encoding="latin-1": Die Dateien sind nicht UTF-8 (Sonderzeichen in den Notizen).
        measurement_raw[_name] = pd.read_csv(_f, sep=";", skiprows=1, encoding="latin-1")

    # Ein Blick in die Daten: jede Zeile ist eine gemessene Person
    # .head() zeigt die ersten 5 Zeilen
    measurement_raw["Winter"].head()
    return (measurement_raw,)


@app.cell
def _(measurement_raw):
    # ------------------------------------------------------------------
    # 2. FILTERN UND BEREINIGEN
    # ------------------------------------------------------------------
    # Nur Erwachsene und Ältere, wie im Paper.
    # df[bedingung] behält nur die Zeilen, in denen die Bedingung True ist.
    # .isin([...]) ist True, wenn der Wert in der Liste vorkommt.
    measurement_dry = measurement_raw["Dry"][measurement_raw["Dry"]["Age"].isin(["Adult", "Elderly"])]
    measurement_winter = measurement_raw["Winter"][
        measurement_raw["Winter"]["Age"].isin(["Adult", "Elderly"])
    ].copy()

    # Straßenzustand vereinheitlichen: Leerzeichen weg, alles klein geschrieben.
    # Dadurch werden "Compact Snow" und "Compact snow" zu EINER Kategorie.
    measurement_winter["Condition"] = measurement_winter["Condition"].str.strip().str.lower()
    #hier wird ein Fehler ausgebessert.

    # Kontrolle: Wie viele Messungen pro Gruppe und Zustand? (vgl. Tabelle 1 im Paper)
    # groupby = in Gruppen aufteilen, size() = Zeilen je Gruppe zählen,
    # unstack() = die zweite Gruppierung (Zustand) als Spalten darstellen
    measurement_winter.groupby(["Age", "Condition"]).size().unstack()
    return measurement_dry, measurement_winter


@app.cell
def _(measurement_dry, measurement_raw, measurement_winter, pd):
    # ------------------------------------------------------------------
    # 3. DIE VIER GESCHWINDIGKEITEN BERECHNEN
    # ------------------------------------------------------------------
    _v = "Speed (km/h)"
    # groupby("Age")[spalte].mean() = Mittelwert der Geschwindigkeit je Altersgruppe
    # Ergebnis ist eine Reihe mit den Einträgen "Adult" und "Elderly"
    _dry = measurement_dry.groupby("Age")[_v].mean()
    _pro_condition = measurement_winter.groupby(["Age", "Condition"])[_v].mean()   # 3 Werte je Gruppe
    _winter = _pro_condition.groupby("Age").mean()                         # Mittel dieser 3

    # float(...) macht aus dem pandas-Wert eine normale Zahl, round(..., 2) rundet
    SPEEDS_KMH = {
        "ad_dry": round(float(_dry["Adult"]), 2),
        "old_dry": round(float(_dry["Elderly"]), 2),
        "ad_winter": round(float(_winter["Adult"]), 2),
        "old_winter": round(float(_winter["Elderly"]), 2),
    }

    # --- Nachrechnen, wie die Werte im ORIGINALCODE entstanden sein könnten ------
    # OHNE Vereinheitlichung (4 Kategorien). Erwachsene: Mittel der 4 Mittelwerte,
    # Ältere: Mittel der 4 MEDIANE. Genau das ergibt 4,81 bzw. 3,89 km/h.
    _raw = measurement_raw["Winter"][measurement_raw["Winter"]["Age"].isin(["Adult", "Elderly"])]
    # _raw.Age ist dasselbe wie _raw["Age"] (Kurzschreibweise für Spalten)
    _code_ad = _raw[_raw.Age == "Adult"].groupby("Condition")[_v].mean().mean()
    _code_old = _raw[_raw.Age == "Elderly"].groupby("Condition")[_v].median().mean()

    comparison_speeds = pd.DataFrame({
        "Group": ["Adult Dry", "Elderly Dry", "Adult Winter", "Elderly Winter"],
        "our value (km/h)": list(SPEEDS_KMH.values()),
        "Paper (Table 1 / Text)": ["5.15", "4.26", "mean of the 3 Conditions", "median of the 3 Conditions"],
        "original code (km/h)": [5.15, 4.26, 4.81, 3.89],
        "code calculated (4 categories)": ["", "", f"{_code_ad:.3f}", f"{_code_old:.3f}"],
        "number of measurements": [
            # (Spalte == Wert) ergibt True/False; .sum() zählt die True = Anzahl Messungen
            int((measurement_dry.Age == "Adult").sum()),
            int((measurement_dry.Age == "Elderly").sum()),
            int((measurement_winter.Age == "Adult").sum()),
            int((measurement_winter.Age == "Elderly").sum()),
        ],
    })
    comparison_speeds
    return (SPEEDS_KMH,)


@app.cell
def _(DATA, SPEEDS_KMH, pd):
    # ------------------------------------------------------------------
    # 4. SPEICHERN -> Eingabe für Notebook 04
    # ------------------------------------------------------------------
    # list(dictionary) = Liste der Schlüssel, .values() = die Werte dazu
    speeds_table = pd.DataFrame({"key": list(SPEEDS_KMH),
                                   "kmh": list(SPEEDS_KMH.values())})
    speeds_table.to_csv(DATA["speeds"], sep=";", index=False)
    print("saved:", DATA["speeds"])
    speeds_table
    return


if __name__ == "__main__":
    app.run()
