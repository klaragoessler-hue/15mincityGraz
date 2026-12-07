import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    #libraries
    import marimo as mo
    import urllib.request #downloading pdfs from internet

    import pandas as pd

    from settings import DATA, RAW, SPEED_URL


    return DATA, RAW, SPEED_URL, pd, urllib


@app.cell
def _(RAW, SPEED_URL, pd, urllib):
    # walking speeds downloading from github from original code and storing locally
    # ------------------------------------------------------------------
    measurement_raw = {}
    for _name in ["Dry", "Winter"]: #2 loops, dry and winter
        _f = RAW / f"Walking_speed_measurements_EW_CH_{_name}.csv" #path for saving
        if not _f.exists():
            urllib.request.urlretrieve(SPEED_URL + _f.name, _f) #downloading if data not already excists
        measurement_raw[_name] = pd.read_csv(_f, sep=";", skiprows=1, encoding="latin-1")


    measurement_raw["Winter"].head()
    return (measurement_raw,)


@app.cell
def _(measurement_raw):
    # filter for adults and elderly == 70+ and clean
    # ------------------------------------------------------------------
    # df[condition] - only keeps condition
    # .isin([...]) is treu if value is in list
    measurement_dry = measurement_raw["Dry"][measurement_raw["Dry"]["Age"].isin(["Adult", "Elderly"])]
    measurement_winter = measurement_raw["Winter"][
        measurement_raw["Winter"]["Age"].isin(["Adult", "Elderly"]) #only keeps the condition Adult and Elderly
    ].copy()

    #unify "Compact Snow" and "Compact snow" 
    measurement_winter["Condition"] = measurement_winter["Condition"].str.strip().str.lower()

    #check how many meassuremnts per group and condition (vgl. Table 1 in paper)
    # groupby = in Gruppen aufteilen, size() = Zeilen je Gruppe zählen,
    # unstack() = die zweite Gruppierung (Zustand) als Spalten darstellen
    measurement_winter.groupby(["Age", "Condition"]).size().unstack()
    return measurement_dry, measurement_winter


@app.cell
def _(measurement_dry, measurement_raw, measurement_winter, pd):
    #calculate walking speeds
    # ------------------------------
    _v = "Speed (km/h)"
    _dry = measurement_dry.groupby("Age")[_v].mean() #mean speeds per agegroup
    _per_condition = measurement_winter.groupby(["Age", "Condition"])[_v].mean()   #mean per agegroup and condition
    _winter = _per_condition.groupby("Age").mean()         #mean of all 3 conditions per age grouß

    #float to convert into normal float with 2 commas
    SPEEDS_KMH = {
        "ad_dry": round(float(_dry["Adult"]), 2),
        "old_dry": round(float(_dry["Elderly"]), 2),
        "ad_winter": round(float(_winter["Adult"]), 2),
        "old_winter": round(float(_winter["Elderly"]), 2),}

    #recalculating spped from original????
    # withou unifying the conditions (4 categories). Adults: mean of the 4 means,
        # elderly: mean of the 4 medinas. This gives exactly 4.81 and 3.89 km/h.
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
            # (collums == values) reurns True/False; .sum() counts the true = meassuremts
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
    #save
    # ------------------------------------------------------------------
    # list(dictionary) = list of keys, .values() = with values
    speeds_table = pd.DataFrame({"key": list(SPEEDS_KMH),
                                   "kmh": list(SPEEDS_KMH.values())})
    speeds_table.to_csv(DATA["speeds"], sep=";", index=False)
    print("saved:", DATA["speeds"])
    speeds_table
    return


if __name__ == "__main__":
    app.run()
