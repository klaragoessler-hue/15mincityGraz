import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import re ## regular expressions: find text patterns, e.g. table rows in the PDF text
    import urllib.request #downloading pdfs from internet
    from pathlib import Path #paths
    import pandas as pd #for tabels
    from pypdf import PdfReader #read text in pdfs

    return Path, PdfReader, mo, pd, re, urllib


@app.cell
def _(Path, mo):
    #settings and paths
    #--------------------------

    _nb_dir = mo.notebook_dir() or Path.cwd() / "notebooks" #fining folder wehre notebook is
    ROOT = Path(_nb_dir).resolve().parent                 #path to main folder
    PDF_FOLDER = ROOT / "data" / "raw" / "city_graz_pdfs"   # creates folder for pdf
    PDF_FOLDER.mkdir(parents=True, exist_ok=True)
    CSV_TARGET = ROOT / "data" / "raw" / "districts_population.csv" #where tables will be stored

    #URL to overview - 1 pdf with all districs in 1 table -- from 21.01.2026
    URL_OVERVIEW = ("https://www.graz.at/cms/dokumente/10022937_7771507/8024c4a9/"
                      "Bev%C3%B6lkerung%20nach%20Bezirken_01.021.2026.pdf")
    # RLS to pdf where all distirics in seperate pdfs
    URL_DISTRICTS = ("https://www1.graz.at/statistik/Bev%C3%B6lkerung/Bezirksauswertungen/"
                  "Bezirk_final_{nr}.pdf")

    #distric names same as in OSM for join
    OSM_NAMES = {
        1: "Innere Stadt", 2: "Sankt Leonhard", 3: "Geidorf", 4: "Lend", 5: "Gries",
        6: "Jakomini", 7: "Liebenau", 8: "Sankt Peter", 9: "Waltendorf", 10: "Ries",
        11: "Mariatrost", 12: "Andritz", 13: "Gösting", 14: "Eggenberg",
        15: "Wetzelsdorf", 16: "Straßgang", 17: "Puntigam",}

    # agegroups as in PDFs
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
    #dowloading pdfs
    # ------------------------------------------------------------------
    def downloading(url, file): #downloads file and returns path
        if not file.exists():
            _request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})  # Set a browser-like User-Agent: some servers reject requests from Python script
            with urllib.request.urlopen(_request, timeout=60) as _answer:
                file.write_bytes(_answer.read())
        return file

    pdf_overview = downloading(URL_OVERVIEW, PDF_FOLDER / "population_per_district_2026.pdf")
    pdf_districts = {
        _nr: downloading(URL_DISTRICTS.format(nr=f"{_nr:02d}"),
                        PDF_FOLDER / f"districts_{_nr:02d}.pdf") # two digits with leading zero
        for _nr in OSM_NAMES                                 #loop over all 17 districs
    }
    print(f"{1 + len(pdf_districts)} ready in  {PDF_FOLDER}") #17 districs plis 1 overview
    return pdf_districts, pdf_overview


@app.cell
def _(PdfReader):
    #functions
    # ------------------------------------------------------------------
    def pdf_text(file): #text from the pdf as string
        return "\n".join(page.extract_text() for page in PdfReader(file).pages)

    def number(text):
        return int(text.replace(".", ""))  #removes dot and tuns text into integer

    return number, pdf_text


@app.cell
def _(OSM_NAMES, number, pd, pdf_overview, pdf_text, re):
    #overview pdf - residents
        # A row in the PDF looks like this:
        #   "Lend 22.341 59% 6.104 16% 9.330 25% 37.775"
        #    Name  Austrian %  EU     %  non-EU   %  Total
        # The pattern below finds exactly such rows. We need the name and the "total".

        #   (?P<name>[^\d\n]+?) group "name": any characters, but no digits
        #   [\d.]+              a number with thousands separator, e.g. 22.341
        #   \d+%                a percentage, e.g. 59%
        #   (?P<total>[\d.]+)   group "total": the last number of the row
        #   \s*$                optional spaces, then end of the line
        # re.MULTILINE: ^ and $ apply to EVERY line, not only to the whole text.
        # r"..." = "raw string": backslashes are not treated as special characters.
    _pattern = re.compile(
        r"^(?P<name>[^\d\n]+?) [\d.]+ \d+% [\d.]+ \d+% [\d.]+ \d+% (?P<total>[\d.]+)\s*$",
        re.MULTILINE,)

    _match = list(_pattern.finditer(pdf_text(pdf_overview))) #finditer finds all matching rows
    assert len(_match) == 17, f"{len(_match)} instead of 17" #controll

    #creating tables overview with 3 rows for all districts
    overview = pd.DataFrame({
        "district_nr": range(1, 18),
        "name_pdf": [t["name"].strip() for t in _match],
        "resident": [number(t["total"]) for t in _match],})

    overview["district"] = overview["district_nr"].map(OSM_NAMES) #replaces number with name
    overview
    return


@app.cell
def _(AGEGROUPS, number, pd, pdf_districts, pdf_text, re):
    # districsts pdfs: primary residences and age groups
    # ------------------------------------
    _lines = []
    for _nr, _file in pdf_districts.items():          # loop over the 17 district PDFs
        _text = pdf_text(_file)                      # full text of the PDF
        _head = re.search(r"im (\d+)\. Bezirk: ([^,\n]+),\s+Stand (\S+)", _text) # checks heady for district and date
        assert int(_head[1]) == _nr, f"PDF {_file.name} belongs to district {_head[1]}" 

        _total = re.search(r"^Gesamt ((?:[\d.]+ ){11}[\d.]+)\s*$", _text, re.MULTILINE)[1].split()
        _pr, _present = number(_total[2]), number(_total[11])   # rows 3 PR and 12 all; pr = primary residence

        _section = _text[_text.index("Altersgruppen in 10-er"):] #gets all age groups
        _age = {}
        for _group in AGEGROUPS: #11groups
            _z = re.search(r"^" + re.escape(_group) + r"((?: [\d.]+){7})\s*$",
                           _section, re.MULTILINE)
            _age[_group] = number(_z[1].split()[-1])

        _lines.append({"district_nr": _nr, "name_pdf": _head[2].strip(), "Reference Date": _head[3],
                   "resident_present": _present, "resident_pr": _pr, **_age}) # one row of the reult table

    district_age = pd.DataFrame(_lines)
    district_age
    return (district_age,)


@app.cell
def _(OSM_NAMES, district_age):
    #70+ residents
    # ------------------------------------------------------------------
    table = district_age.copy() #copy table with distrect and distric number
    table["district"] = table["district_nr"].map(OSM_NAMES)

    table["age_70plus"] = table[["70 - 79", "80 - 89", "90 - 99", "100 +"]].sum(axis=1) #sum of 70+ per district


    _pr = table["resident_pr"].sum() 
    _70 = table["age_70plus"].sum()
    print(f"Graz total: {table['resident_present'].sum():,} present,"
          f" {_pr:,} Primary Residneces, 70+ {_70:,.0f} ({_70 / _pr:.1%})")
    table[["district_nr", "district", "resident_present", "resident_pr", "age_70plus"]]
    return (table,)


@app.cell
def _(CSV_TARGET, pd, table):
    #create CSV
    # ------------------------------------------------------------------
    csv_new = pd.DataFrame({
        "district_nr": table["district_nr"],
        "district": table["district"],
        "resident": table["resident_present"],
        "resident_pr": table["resident_pr"],
        "age_70plus": table["age_70plus"],})


    _same = CSV_TARGET.exists() and pd.read_csv(CSV_TARGET, sep=";").equals(csv_new) #checks if something has changed or sill the same
    if _same:
        print("nothing changed", CSV_TARGET)
    else:
        if CSV_TARGET.exists():
            print("changes!!.")


        csv_new.to_csv(CSV_TARGET, sep=";", index=False, lineterminator="\n",
                       float_format="%.4f") #4 commas
        print("Written:", CSV_TARGET)
    csv_new
    return


if __name__ == "__main__":
    app.run()
