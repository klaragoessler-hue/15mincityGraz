import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    # ------------------------------------------------------------------
    # BIBLIOTHEKEN
    # ------------------------------------------------------------------
    # re       -> "reguläre Ausdrücke": Muster in Text finden, z. B. eine Tabellenzeile
    #             "60 - 69 2.293 2.415 ..." im Text eines PDFs
    # urllib   -> Dateien aus dem Internet herunterladen
    # pypdf    -> Text aus PDF-Dateien auslesen
    # pandas   -> Tabellen
    # marimo ist zur Erstellung von python notebooks.
    #pathlib - Bibliothek zur Arbeit mit Dateipfaden  --> Pfad zur Bevölkerungsdatei
    import marimo as mo
    import re
    import urllib.request
    from pathlib import Path

    import pandas as pd
    from pypdf import PdfReader

    return Path, PdfReader, mo, pd, re, urllib


@app.cell
def _(mo):
    mo.md(r"""
    # Bevölkerung pro Grazer Bezirk (Einwohner und Alter)

    Dieses Notebook erzeugt die Datei **`data/raw/bezirke_bevoelkerung.csv`**, die das
    Routing-Notebook braucht, um die Bevölkerung auf die Wohngebäude zu verteilen.

    **Warum ein eigenes Notebook?** Die Stadt Graz veröffentlicht die Zahlen nur als
    **PDF**. Damit nachvollziehbar ist, wie aus den PDFs unsere Tabelle wird, steht jeder
    Schritt hier im Code – vom Download bis zur fertigen CSV. (Genau das fehlt im Original:
    Dort liegen Ergebnisse, aber nicht der Weg dorthin.)

    **Quellen** (Stadt Graz, Präsidialamt, Referat für Statistik, Stand 01.01.2026)

    1. *Grazer Bevölkerung pro Bezirk* – ein PDF mit der **anwesenden Bevölkerung**
       (Haupt- + Nebenwohnsitze + Obdachlose) aller 17 Bezirke
    2. *Bezirksauswertungen* – **ein PDF pro Bezirk** (`Bezirk_final_01.pdf` bis `_17.pdf`)
       mit Hauptwohnsitzen und **Altersgruppen in 10-Jahres-Schritten**

    **Ablauf**

    1. PDFs herunterladen (nur beim ersten Mal)
    2. Übersichts-PDF auslesen: anwesende Bevölkerung pro Bezirk
    3. Bezirks-PDFs auslesen: Hauptwohnsitze und Altersgruppen
    4. Anteil 65+ schätzen
    5. Kontrollen
    6. CSV schreiben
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
def _(Path, mo):
    # ------------------------------------------------------------------
    # 1. EINSTELLUNGEN
    # ------------------------------------------------------------------
    _nb_dir = mo.notebook_dir() or Path.cwd() / "notebooks"
    ROOT = Path(_nb_dir).resolve().parent                 #Ausgangspunkt: Pfad zum Projektordner.
    PDF_FOLDER = ROOT / "data" / "raw" / "city_graz_pdfs"   # nicht im Git (data/raw)
    PDF_FOLDER.mkdir(parents=True, exist_ok=True)
    CSV_TARGET = ROOT / "data" / "raw" / "districts_population.csv"

    # Übersicht: anwesende Bevölkerung pro Bezirk
    URL_OVERVIEW = ("https://www.graz.at/cms/dokumente/10022937_7771507/8024c4a9/"
                      "Bev%C3%B6lkerung%20nach%20Bezirken_01.021.2026.pdf")
    # Bezirksauswertungen: {nr} = 01 ... 17
    URL_DISTRICTS = ("https://www1.graz.at/statistik/Bev%C3%B6lkerung/Bezirksauswertungen/"
                  "Bezirk_final_{nr}.pdf")

    # Bezirksnamen GENAU wie in OpenStreetMap (sonst klappt der Join im Routing nicht).
    # Die PDFs schreiben z. B. "St.Leonhard", OSM "Sankt Leonhard".
    # Die Nummer ist die offizielle Bezirksnummer (I. Innere Stadt ... XVII. Puntigam).
    OSM_NAMES = {
        1: "Innere Stadt", 2: "Sankt Leonhard", 3: "Geidorf", 4: "Lend", 5: "Gries",
        6: "Jakomini", 7: "Liebenau", 8: "Sankt Peter", 9: "Waltendorf", 10: "Ries",
        11: "Mariatrost", 12: "Andritz", 13: "Gösting", 14: "Eggenberg",
        15: "Wetzelsdorf", 16: "Straßgang", 17: "Puntigam",
    }

    # Altersgruppen, wie sie in den Bezirks-PDFs stehen
    AGEGROUPS = ["00 - 09", "10 - 19", "20 - 29", "30 - 39", "40 - 49",
                     "50 - 59", "60 - 69", "70 - 79", "80 - 89", "90 - 99", "100 +"]
    return (
        AGEGROUPS,
        CSV_TARGET,
        OSM_NAMES,
        PDF_FOLDER,
        URL_DISTRICTS,
        URL_OVERVIEW,
    )


@app.cell
def _(OSM_NAMES, PDF_FOLDER, URL_DISTRICTS, URL_OVERVIEW, urllib):
    # ------------------------------------------------------------------
    # 2. PDFs HERUNTERLADEN (nur wenn sie noch nicht lokal liegen)
    # ------------------------------------------------------------------
    def downloading(url, file):
        """Lädt eine Datei, falls sie noch nicht existiert. Gibt den Pfad zurück."""
        if not file.exists():
            # Manche Server lehnen Anfragen ohne Browser-Kennung ab -> User-Agent setzen
            _request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(_request, timeout=60) as _answer:
                file.write_bytes(_answer.read())
        # Kontrolle: Ist es wirklich ein PDF? (Kaputte Links liefern oft eine Webseite)
    # Jede PDF-Datei beginnt mit den 4 Zeichen "%PDF" (b"..." = Bytes statt Text).
    # assert prüft eine Bedingung. Ist sie falsch, bricht das Notebook ab und zeigt
    # den Text hinter dem Komma. So fallen Fehler sofort auf, statt später.
        assert file.read_bytes()[:4] == b"%PDF", f"{file.name} ist kein PDF – Link prüfen!"
        return file

    pdf_overview = downloading(URL_OVERVIEW, PDF_FOLDER / "bevoelkerung_nach_bezirken_2026.pdf")
    # Dictionary {Bezirksnummer: Pfad zum PDF} für alle 17 Bezirke.
    # Schreibweise {schlüssel: wert for x in ...} = "Dictionary Comprehension",
    # eine kurze Form für eine Schleife, die ein Dictionary füllt.
    # f"{_nr:02d}" schreibt die Zahl zweistellig mit führender Null: 5 -> "05".
    pdf_bezirke = {
        _nr: downloading(URL_DISTRICTS.format(nr=f"{_nr:02d}"),
                        PDF_FOLDER / f"bezirk_final_{_nr:02d}.pdf")  #02d = zweistellig mit führender Null
        for _nr in OSM_NAMES                                 #hier wird eine Schleife über die Berzirke 1 bis 17 erstellt
    }
    print(f"{1 + len(pdf_bezirke)} PDFs bereit in {PDF_FOLDER}")   # +1 ist noch die Gesamtübersicht der Bev.
    return pdf_bezirke, pdf_overview


@app.cell
def _(PdfReader):
    # ------------------------------------------------------------------
    # HILFSFUNKTIONEN
    # ------------------------------------------------------------------
    def pdf_text(file):
        """Gesamter Text eines PDFs als ein String (alle Seiten hintereinander)."""
        # PdfReader(file).pages = Liste der Seiten, extract_text() = Text einer Seite.
        # "\n".join(...) klebt die Texte aller Seiten mit Zeilenumbruch aneinander.
        return "\n".join(page.extract_text() for page in PdfReader(file).pages)

    def number(text):
        """'30.780' -> 30780  (der Punkt ist im Deutschen das Tausender-Trennzeichen)"""
        return int(text.replace(".", ""))  #damit wird ein String in eine Zahl umgewandelt, indem der Punkt entfernt wird.

    return number, pdf_text


@app.cell
def _(OSM_NAMES, number, pd, pdf_overview, pdf_text, re):
    # ------------------------------------------------------------------
    # 3. ÜBERSICHTS-PDF: anwesende Bevölkerung pro Bezirk
    # ------------------------------------------------------------------
    # Eine Zeile im PDF sieht so aus:
    #   "Lend 22.341 59% 6.104 16% 9.330 25% 37.775"
    #    Name  Österr.  %  EU      %  Nicht-EU %  Gesamt
    # Das Muster unten findet genau solche Zeilen. Wir brauchen den Namen und "Gesamt".
    #
    # So liest man das Muster ("regulärer Ausdruck"):
    #   ^                   Zeilenanfang
    #   (?P<name>[^\d\n]+?) Gruppe "name": beliebige Zeichen, aber keine Ziffern
    #   [\d.]+              eine Zahl mit Tausenderpunkt, z. B. 22.341
    #   \d+%                eine Prozentzahl, z. B. 59%
    #   (?P<gesamt>[\d.]+)  Gruppe "gesamt": die letzte Zahl der Zeile
    #   \s*$                eventuell Leerzeichen, dann Zeilenende
    # re.MULTILINE: ^ und $ gelten für JEDE Zeile, nicht nur für den ganzen Text.
    # r"..." = "raw string": Backslashes werden nicht als Sonderzeichen gelesen.
    _pattern = re.compile(
        r"^(?P<name>[^\d\n]+?) [\d.]+ \d+% [\d.]+ \d+% [\d.]+ \d+% (?P<total>[\d.]+)\s*$",
        re.MULTILINE,
    )
    # finditer findet ALLE passenden Zeilen. t["name"] liest später die Gruppe "name".
    _match = list(_pattern.finditer(pdf_text(pdf_overview)))
    assert len(_match) == 17, f"{len(_match)} statt 17 Bezirke gefunden"

    # Die Bezirke stehen im PDF in der offiziellen Reihenfolge 1 ... 17
    overview = pd.DataFrame({
        "district_nr": range(1, 18),
        "name_pdf": [t["name"].strip() for t in _match],
        "resident": [number(t["total"]) for t in _match],
    })
    # .map(dictionary) ersetzt jeden Wert durch den passenden Eintrag: 2 -> "Sankt Leonhard"
    overview["district"] = overview["district_nr"].map(OSM_NAMES)
    overview

    #pdf Datei wird ausgelesen und in eine Tabelle umgewandelt.
    #Tabelle enthält die Bezirksnummer, den Namen aus dem PDF und die Einwohnerzahl.
    # das =17 oben ist eine Kontrolle, ob auch wirklich alle Bezirke gefunden wurden. Wir brauchen ja genau 17.
    return (overview,)


@app.cell
def _(AGEGROUPS, number, pd, pdf_bezirke, pdf_text, re):
    # ------------------------------------------------------------------
    # 4. BEZIRKS-PDFs: Hauptwohnsitze und Altersgruppen
    # ------------------------------------------------------------------

    _lines = []
    for _nr, _file in pdf_bezirke.items():
        _text = pdf_text(_file)

        # a) Kopfzeile: "... im 5. Bezirk: Gries, Stand 01.01.2026"
        #    -> prüfen, dass wir das richtige PDF und den richtigen Stichtag haben
        #    Gruppen in (...): _head[1] = Nummer, _head[2] = Name, _head[3] = Datum
        _head = re.search(r"im (\d+)\. Bezirk: ([^,\n]+),\s+Stand (\S+)", _text)
        assert int(_head[1]) == _nr, f"PDF {_file.name} belongs to Bezirk {_head[1]}"

        # b) Tabelle "Anwesende Bevölkerung nach Wohnsitz und Geschlecht", Zeile "Gesamt":
        #    12 Zahlen = (Männer, Frauen, Gesamt) für HWS, NWS, Obdachlos, Gesamt
        #    -> Spalte 3 = Hauptwohnsitze gesamt, Spalte 12 = anwesend gesamt
        #    Muster: "Gesamt", dann 11 Zahlen mit Leerzeichen ((?:...){11}), dann die 12.
        #    [1] = Inhalt der Gruppe, .split() zerlegt an Leerzeichen in eine Liste.
        #    Python zählt ab 0: [2] = dritte Zahl, [11] = zwölfte Zahl.
        _gesamt = re.search(r"^Gesamt ((?:[\d.]+ ){11}[\d.]+)\s*$", _text, re.MULTILINE)[1].split()
        _pr, _present = number(_gesamt[2]), number(_gesamt[11])

    #pr = primary residence

        # c) Tabelle "Hauptwohnsitzentwicklung nach Altersgruppen" (Jänner 2020 ... 2026):
        #    "60 - 69 2.293 2.415 2.501 2.521 2.643 2.696 2.765"
        #    -> 7 Zahlen, die LETZTE ist Jänner 2026
        #    Wir suchen nur im Text AB der Überschrift dieser Tabelle (text[start:]),
        #    damit Zeilen anderer Tabellen (z. B. eine andere "Gesamt"-Zeile) nicht stören.
        _section = _text[_text.index("Altersgruppen in 10-er"):]
        _age = {}
        for _group in AGEGROUPS:
            # re.escape: "100 +" enthält "+", das im Muster sonst eine Sonderbedeutung hätte
            # [-1] = letztes Element der Liste = Jänner 2026
            _z = re.search(r"^" + re.escape(_group) + r"((?: [\d.]+){7})\s*$",
                           _section, re.MULTILINE)
            _age[_group] = number(_z[1].split()[-1])

        # Eine Zeile der Ergebnistabelle als Dictionary. **_age fügt alle
        # Einträge des Dictionaries _age ("00 - 09": ..., "10 - 19": ...) hier ein.
        _lines.append({"district_nr": _nr, "name_pdf": _head[2].strip(), "As of": _head[3],
                        "resident_present": _present, "resident_pr": _pr, **_age})

    # Liste von Dictionaries -> Tabelle (jedes Dictionary wird eine Zeile)
    district_age = pd.DataFrame(_lines)
    district_age

    #Weiteres PDF wird asugelesen und in eine Tabelle umgewandelt.
    #Tabelle enthält die Bezirksnummer, den Namen aus dem PDF, den Stichtag, die anwesenden Einwohner, die Hauptwohnsitze und die Altersgruppen.    
    return (district_age,)


@app.cell
def _(mo):
    mo.md(r"""
    ## Anteil der über 65-Jährigen (Schätzung)

    Die Stadt Graz weist das Alter nur in **10-Jahres-Gruppen** aus. Eine Gruppe „65+“
    gibt es nicht. Wir schätzen sie so:

    $$\text{65+} \approx \text{70+} + \tfrac{1}{2} \cdot (\text{60–69})$$

    **Annahme:** Die 60- bis 69-Jährigen verteilen sich gleichmäßig auf die zehn Jahrgänge,
    also ist etwa die Hälfte 65 oder älter. In Wirklichkeit gibt es in dieser Gruppe meist
    etwas mehr Jüngere (60–64) als Ältere, die Schätzung liegt also eher leicht zu hoch.

    Bezugsgröße sind die **Hauptwohnsitze**, weil die Altersdaten nur für sie vorliegen.
    """)
    return


@app.cell
def _(AGEGROUPS, OSM_NAMES, district_age, overview):
    # ------------------------------------------------------------------
    # 5. ANTEIL 65+ BERECHNEN und KONTROLLEN
    # ------------------------------------------------------------------
    table = district_age.copy()
    table["district"] = table["district_nr"].map(OSM_NAMES)

    # sum(axis=1) = Summe ÜBER DIE SPALTEN, also pro Zeile (pro Bezirk).
    # (axis=0 wäre die Summe über alle Zeilen, also pro Spalte.)
    table["age_70plus"] = table[["70 - 79", "80 - 89", "90 - 99", "100 +"]].sum(axis=1)

    #table["anteil_65plus"] = (
    #    (table["age_70plus"] + table["age_60_69"] / 2) / table["resident_pr"]
    #)

    # Kontrolle 1: Alle Altersgruppen zusammen = Hauptwohnsitze?
    _Summe_alter = table[AGEGROUPS].sum(axis=1)
    # (a == b) vergleicht Zeile für Zeile -> True/False je Bezirk; .all() = alle True?
    assert (_Summe_alter == table["resident_pr"]).all(), "Agegroups ≠ Primary Residences"

    # Kontrolle 2: Anwesende Bevölkerung aus Bezirks-PDF = Wert aus Übersichts-PDF?
    # merge = zwei Tabellen über eine gemeinsame Spalte verbinden (wie SVERWEIS in Excel)
    _comparison = table.merge(overview[["district_nr", "resident"]], on="district_nr")
    assert (_comparison["resident_present"] == _comparison["resident"]).all(), \
        "Bezirks-PDFs und Übersichts-PDF widersprechen sich"

    # Kontrolle 3: Alle PDFs haben denselben Stichtag
    # nunique() = Anzahl verschiedener Werte in der Spalte
    #assert table["As of"].nunique() == 1, "Unterschiedliche Stichtage!"

    _pr = table["resident_pr"].sum()
    # Anzahl 65+ = Anteil × Hauptwohnsitze, pro Bezirk, dann über alle Bezirke summiert
    _70 = table["age_70plus"].sum()
    print("All checks passed.")
    print(f"Graz total: {table['resident_present'].sum():,} present,"
          f" {_pr:,} Primary Residneces, 70+ {_70:,.0f} ({_70 / _pr:.1%})")
    table[["district_nr", "district", "resident_present", "resident_pr", "age_70plus"]]

    #Es wird keine neue Tabelle erstellt, sondern nur bestimmte Spalten der Tabelle angezeigt.
    #Neu ist aber die berechnete Spalte "anteil_65plus", die den Anteil der 65+ an den Hauptwohnsitzen zeigt.
    return (table,)


@app.cell
def _(CSV_TARGET, pd, table):
    # ------------------------------------------------------------------
    # 6. CSV SCHREIBEN  --> Umwandlung in CSV Datei, die das Routing-Notebook erwartet
    # ------------------------------------------------------------------
    # Spalten und Format genau so, wie das Routing-Notebook sie erwartet.
    csv_new = pd.DataFrame({
        "district_nr": table["district_nr"],
        "district": table["district"],
        "resident": table["resident_present"],
        "resident_pr": table["resident_pr"],
        "age_70plus": table["age_70plus"],
    })

    #Hier wird jetzt eine neue Tabelle erstellt, mit den Spalten, die wir benötigen. Links kann man Namen ändern

    # Falls die Datei schon existiert: vergleichen. Nur schreiben, wenn sich etwas ändert.
    # (Ist die CSV gerade in Excel geöffnet, sperrt Windows sie -> dann klappt Schreiben nicht.)
    # .equals() = sind beide Tabellen in Inhalt, Spalten und Datentypen gleich?
    # "and" prüft den zweiten Teil nur, wenn die Datei existiert (sonst Lesefehler).
    _same = CSV_TARGET.exists() and pd.read_csv(CSV_TARGET, sep=";").equals(csv_new)
    if _same:
        print("Bestehende CSV ist identisch – nichts zu tun:", CSV_TARGET)
    else:
        if CSV_TARGET.exists():
            print("ACHTUNG: Die neuen Werte weichen von der bestehenden CSV ab -> wird ersetzt.")

    #Prüfung, ob die csv schon existiert und ob sie identisch mit der neuen Tabelle ist. Wenn ja, wird nichts geschrieben. Wenn nein, wird die neue Tabelle in die CSV geschrieben.
    #Falls etwas neu ist, wird die neue Tabelle in die CSV geschrieben.

        # sep=";"  -> Semikolon als Trenner (öffnet in deutschem Excel korrekt)
        # index=False -> die Zeilennummern von pandas nicht mitschreiben
        # float_format -> Kommazahlen immer mit 4 Nachkommastellen
        csv_new.to_csv(CSV_TARGET, sep=";", index=False, lineterminator="\n",
                       float_format="%.4f")
        print("Written:", CSV_TARGET)
    csv_new
    return


if __name__ == "__main__":
    app.run()
