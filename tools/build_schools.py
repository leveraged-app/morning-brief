"""Makes docs/assets/schools.json, the list behind "Add your school". Free, and only needed about once a year.

    python tools/build_schools.py

Sources, both official and public:
- United States: IPEDS, the US Department of Education's list (file HD2024, "Institutional Characteristics"). Kept: every active
  school that grants degrees.
- Canada: the Directory of Educational Institutions in Canada, run by CICIC for the provinces' education ministers. Kept: every
  recognized or authorized university, college and theological school. Left out: Quebec's college research centres, which
  have no students, and second entries for one school's other campuses or provinces.
The file holds only names, short names and the province or state. To use a newer US list, change IPEDS below.
"""
import csv
import html
import io
import json
import re
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

IPEDS = "https://nces.ed.gov/ipeds/datacenter/data/HD2024.zip"
CICIC = "https://www.cicic.ca/869/do_an_advanced_search_in_the_directory_of_educational_institutions_in_canada.canada"
OUT = Path(__file__).resolve().parent.parent / "docs/assets/schools.json"

# The app's own names for these, shown before anyone searches. People already have them on their profiles and in the school
# rankings, so never rename one. [name in the app, name in the directory, other things people type]
TOP = [
    ["Wilfrid Laurier (Lazaridis)", "Wilfrid Laurier University", "wlu laurier"], ["Waterloo", "University of Waterloo", "uw uwaterloo"],
    ["Western (Ivey)", "Western University", "uwo western ontario"], ["Queen's (Smith)", "Queen's University", ""],
    ["Toronto (Rotman)", "University of Toronto", "uoft u of t"], ["York (Schulich)", "York University", ""],
    ["McGill (Desautels)", "McGill University", ""], ["UBC (Sauder)", "University of British Columbia", ""],
    ["TMU (Ted Rogers)", "Toronto Metropolitan University", "ryerson"], ["McMaster (DeGroote)", "McMaster University", "mac"],
    ["Ottawa (Telfer)", "University of Ottawa", "uottawa"], ["Carleton (Sprott)", "Carleton University", ""],
    ["Concordia (John Molson)", "Concordia University", "jmsb"], ["Alberta", "University of Alberta", "ualberta u of a"],
    ["Calgary (Haskayne)", "University of Calgary", "ucalgary u of c"], ["Guelph (Lang)", "University of Guelph", ""],
    ["Brock (Goodman)", "Brock University", ""], ["Dalhousie (Rowe)", "Dalhousie University", "dal"]]
# Names people know better than the directory's
RENAME = {"École des Hautes Études Commerciales de Montréal": "HEC Montréal", "École Polytechnique de Montréal": "Polytechnique Montréal",
          "Télé-université (Téluq)": "Université TÉLUQ", "Concordia University of Edmonton, Alberta": "Concordia University of Edmonton",
          "Grant MacEwan University": "MacEwan University", "Cégep John Abbott College": "John Abbott College",
          "Pontifical Faculty of the Immaculate Conception at the Dominican House of Studies": "Dominican House of Studies"}
ALSO = {"Simon Fraser University": "sfu beedie", "University of Victoria": "uvic gustavson", "University of Saskatchewan": "usask edwards",
        "University of Manitoba": "asper", "University of New Brunswick": "unb", "Memorial University of Newfoundland": "mun",
        "St. Francis Xavier University": "stfx", "Saint Mary's University": "smu sobey", "Université de Montréal": "udem",
        "Université du Québec à Montréal": "uqam esg", "HEC Montréal": "hec ecole des hautes etudes commerciales", "Polytechnique Montréal": "ecole poly", "École de technologie supérieure": "ets",
        "Ontario Tech University": "uoit", "British Columbia Institute of Technology": "bcit", "University of Windsor": "odette",
        "Northern Alberta Institute of Technology": "nait", "Southern Alberta Institute of Technology": "sait",
        "Mount Royal University": "mru", "Thompson Rivers University": "tru", "Kwantlen Polytechnic University": "kpu",
        "University of Northern British Columbia": "unbc", "University of Prince Edward Island": "upei",
        "University of the Fraser Valley": "ufv", "Vancouver Island University": "viu", "Nova Scotia Community College": "nscc",
        "Seneca College": "seneca polytechnic", "Humber College": "humber polytechnic", "Fleming College": "sir sandford",
        "Harvard University": "hbs", "University of Pennsylvania": "wharton upenn penn", "New York University": "nyu stern",
        "Massachusetts Institute of Technology": "mit sloan", "Columbia University in the City of New York": "columbia university"}
STATES = dict(x.split("=") for x in (
    "AL=Alabama,AK=Alaska,AZ=Arizona,AR=Arkansas,CA=California,CO=Colorado,CT=Connecticut,DE=Delaware,DC=Washington DC,FL=Florida,GA=Georgia,"
    "HI=Hawaii,ID=Idaho,IL=Illinois,IN=Indiana,IA=Iowa,KS=Kansas,KY=Kentucky,LA=Louisiana,ME=Maine,MD=Maryland,MA=Massachusetts,MI=Michigan,"
    "MN=Minnesota,MS=Mississippi,MO=Missouri,MT=Montana,NE=Nebraska,NV=Nevada,NH=New Hampshire,NJ=New Jersey,NM=New Mexico,NY=New York,"
    "NC=North Carolina,ND=North Dakota,OH=Ohio,OK=Oklahoma,OR=Oregon,PA=Pennsylvania,RI=Rhode Island,SC=South Carolina,SD=South Dakota,"
    "TN=Tennessee,TX=Texas,UT=Utah,VT=Vermont,VA=Virginia,WA=Washington,WV=West Virginia,WI=Wisconsin,WY=Wyoming,PR=Puerto Rico,GU=Guam,"
    "AS=American Samoa,MP=Northern Mariana Islands,FM=Micronesia,PW=Palau,VI=US Virgin Islands,MH=Marshall Islands").split(","))
# American schools with a small site in Canada: the American list has them
FOREIGN = {"Adler University", "City University of Seattle", "Fairleigh Dickinson University", "Lawrence Technological University",
           "New York Institute of Technology", "Northeastern University", "University of Portland", "Westcliff University"}
# Quebec files its colleges' research centres as public colleges. Real ones start with one of these
TEACHES = re.compile(r"^(C[ée]gep|Coll[eè]ge|Champlain|Conservatoire|Dawson|Vanier|Heritage|John Abbott|École|Kiuna|Macdonald|Royal Military|"
                     r"Institut (de technologie agro|de tourisme|maritime))")


def get(url, data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, body, {"User-Agent": "Mozilla/5.0"}), timeout=90) as r:
        return r.read(), r.geturl()


def tidy(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", s)).replace("’", "'")).strip()


def american():
    """(size, name, state, city, short names)"""
    z = zipfile.ZipFile(io.BytesIO(get(IPEDS)[0]))
    raw = z.read(next(n for n in z.namelist() if n.lower().endswith(".csv")))
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    for x in csv.DictReader(io.StringIO(text)):
        if x["ICLEVEL"] not in ("1", "2") or x["DEGGRANT"] != "1" or x["CYACTIVE"] != "1" or x["SECTOR"] == "0":
            continue
        name = tidy(x["INSTNM"])
        name = RENAME.get(name, name)
        short = [s.strip() for s in re.split(r"\||;|,|  +", x["IALIAS"]) if s.strip() and s.strip().lower() not in name.lower()]
        yield max(0, int(x["INSTSIZE"])), name, STATES[x["STABBR"]], tidy(x["CITY"]), " ".join(short)[:90]


def canadian():
    """(kind, name, province, city), from all pages of the directory's search"""
    def hidden(t):
        out = {}
        for tag in re.findall(r"<input[^>]*>", t):
            a = dict(re.findall(r'(\w+)="([^"]*)"', tag))
            if a.get("type") in ("hidden", "text") and "name" in a:
                out[a["name"]] = html.unescape(a.get("value", ""))
        return out
    box = "ctl00$Main$EducationDirectory$"
    page = get(CICIC)[0].decode()
    form = {**hidden(page), box + "Chketab_university": "on", box + "Chketab_college": "on", box + "EDsearch": ""}
    raw, url = get(CICIC, form)
    page, seen = raw.decode(), {}
    total = int(re.search(r"(\d+) results? in", page).group(1))
    while True:
        for row in re.findall(r'(?s)<tr class="rg(?:Alt)?Row".*?</tr>', page):
            c = [tidy(x) for x in re.findall(r"(?s)<td[^>]*>(.*?)</td>", row)]
            seen[c[0]] = {"name": c[1], "city": c[2], "where": c[7], "owner": c[8], "kind": c[9], "status": c[10]}
        more = re.search(r'<button[^>]*name="([^"]+)"[^>]*title="Next Page"', page)
        if len(seen) >= total or not more:
            break
        page = get(url, {**hidden(page), "__EVENTTARGET": more.group(1), "__EVENTARGUMENT": ""})[0].decode()
    if len(seen) != total:
        raise SystemExit(f"The Canadian directory gave {len(seen)} of {total} schools. Try again later.")
    return list(seen.values())


def clean_canadian(rows):
    names = {r["name"] for r in rows}
    out = {}
    for r in rows:
        n, kind = r["name"], r["kind"]
        if kind not in ("university", "college", "theological school") or not r["status"] or not r["where"]:
            continue   # no province = a foreign school's small site
        if r["where"] == "Quebec" and r["owner"] in ("Public", "Non-profit") and re.search(r"\b(Centre|recherche|innov\w*|transfert)\b", n, re.I) and not TEACHES.match(n):
            continue
        if r["where"] == "Quebec" and r["owner"] == "Public" and kind == "college" and not TEACHES.match(n):
            continue
        if "@distance" in n or n == "Victoria College of Victoria University":
            continue
        # "University of Waterloo Renison University College" is Renison, which is part of Waterloo
        for p in sorted(names, key=len, reverse=True):
            if n != p and n.startswith(p + " ") and re.match(r"[A-ZÉ]", n[len(p) + 1:]):
                n = n[len(p) + 1:]
                break
        n = re.sub(r" \((?!Téluq)[^)]*\)$", "", n)
        n = re.sub(r"( of Applied Arts and Technology| Institute of Technology and Advanced Learning| d'arts appliqués et de technologie|,? [Ii]nc\.?)$", "", n)
        n = re.sub(r" - Vancouver$| - Laurentian Leadership Centre$|, (Toronto|Vancouver)$", "", n)
        n = RENAME.get(n, n)
        if n in FOREIGN:
            continue
        size = 6 if kind == "university" and r["status"] == "Recognized" else 5 if r["owner"] == "Public" else 2
        if n not in out or size > out[n][0]:
            out[n] = (size, n, r["where"], r["city"], "")
    return list(out.values())


def main():
    us = list(american())
    ca = clean_canadian(canadian())
    top = {real: short for _, real, short in TOP}
    missing = [x for x in top if x not in {c[1] for c in ca}]
    if missing:
        raise SystemExit(f"Not in the Canadian directory any more: {missing}")
    rows = [x for x in ca if x[1] not in top] + us
    rows = list({x[1:4]: x for x in rows}.values())   # one entry for two sites in the same city
    # Two schools with the same name get their state, or their city if they share that too (so Nebraska's York isn't taken for Toronto's)
    twice, near = Counter([x[1] for x in rows] + list(top)), Counter(x[1:3] for x in rows)
    rows = [(x[0], x[1] if twice[x[1]] == 1 else f"{x[1]} ({x[3] if near[x[1:3]] > 1 else x[2]})", *x[2:]) for x in rows]
    rows.sort(key=lambda x: (-x[0], x[1]))   # bigger ones first, which settles ties in a search
    where = sorted({x[2] for x in rows} | {c[2] for c in ca})
    home = {c[1]: c[2] for c in ca}
    data = {"places": where,
            "top": [[name, where.index(home[real]), f"{real} {short}".strip()] for name, real, short in TOP],
            "list": [[x[1], where.index(x[2])] + ([s] if (s := f"{x[4]} {ALSO.get(x[1], '')}".strip()) else []) for x in rows]}
    names = [x[0] for x in data["top"] + data["list"]]
    bad = [n for n in names if len(n) > 80 or re.search("[<>]", n)] + [n for n, k in Counter(names).items() if k > 1]
    if bad:
        raise SystemExit(f"These names can't be saved: {bad}")
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(ca)} schools in Canada and {len(us)} in the US, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
