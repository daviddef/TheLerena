#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Roots & Routes: the tree page for this archive, built from this archive's own committed data.

    python3 tools/build-tree-page.py            # rebuild data/tree-page/ (tree.json, atlas-data.json, roots.html) and site/public/roots-links.json
    python3 tools/build-tree-page.py --check    # exit 1 if the page is older than the data it was built from

WHERE THE PEOPLE COME FROM. There is no committed GEDCOM. The people are the ones site/src/data/people.json holds (written from data/lerena-register.tsv by
tools/build-people.py), minus every person it marks `living` or `noindex` (a held-out or undated stub): a living person is a name, relationships, a town and
a country in that file and is not drawn, and nobody is drawn who has no page of their own. The rest is turned into a small GEDCOM
(data/tree-page/people.ged, not committed) and handed to the family-tree-page skill's converter, vendored in tools/tree-page/ so CI and other sessions do not
depend on ~/.claude. The converter then adds its own floor: nobody with no death recorded and a birth year in the last 110 years is drawn.

WHAT IS FOLLOWED. A father, mother, spouse or child link is followed unless it rests only on a family tree (`via: tree`), as tools/build-family-lines.py and
tools/build-lines.py do not follow one either. A birth year is the register's; a person with no birth year is dated only from a parent, child or spouse who
has one (the converter flags it) and is not drawn when none has.

DATES. The converter reads a bare year as exact, and this archive's bare years mostly are not (a census age, an index, a passenger list). So an approximate
year is written to the GEDCOM as «ABT 1875» and the converter flags it (`bye` for a birth, `dya` for a death): every year the register marks circa, every
bare year except the ones listed by hand in EXACT_BIRTH_YEAR / EXACT_DEATH_YEAR with the record that states them, and the few fuller dates in APPROX_BIRTH.
A year not on a list is approximate. `dye` is the converter's alone and means NO year of death is recorded. A day that is only a placeholder (PLACEHOLDER_DAY)
is not published as a full date.

SEX is not held by this archive, and is never inferred from a given name. It is stated only where the register's own data states or entails it: a person
named as a father or a mother in a parent link, or a title in the register's name (Don, Dona). Everyone else has no SEX line, the converter says 'u', and the
viewer uses neutral words (parent, child, spouse, sibling, uncle or aunt); tree.report.json (adapter.sex_unknown_drawn) says how many that is.

COLOUR is the surname of the person's name (the capitalised word of the register, the first when there are two), taken to its family in the Record Atlas
catalogue (data/surname-families.json, read here, never copied): which spellings are one name is the catalogue's to say (surname-variants skill), and this
archive keeps no list of them. A surname the catalogue does not hold is its own colour. The seven commonest are coloured; the rest share the last.

PLACES are resolved through data/tree-page/place_map.json, never guessed. The register gives a person one place, the BIRTHPLACE AS PRINTED (its `where
found` is the search that produced the person, not a residence). It holds NO death place: those are read from the few tables of this archive that record one
beside the death (death_places(), which says which row is which person). Nobody else has a place of death on the page (`dpu`): never the birth place, a burial
place or a residence in its stead, and a death place written only in a note is not read. A birth place string is
placed where data/era-ground.tsv decided it (the town of that row, at that town's point in data/era-towns.tsv, with the country the Atlas's geo.country_of
gives for the point); a string era-ground.tsv refused (no town) stays unresolved unless data/tree-page/place-additions.json decides it, with its reason, or
the Atlas names it once, in the country the string itself names (the converter's). A point that stands for a department or a section is
labelled as the town era-towns.tsv gives, and says so in `how`. Anything unresolved is listed in tree.report.json (unresolved_places); the person is then
drawn at a relative's birth place (and the page says so) or, with no relative placed, not drawn.
"""
import argparse, collections, datetime, hashlib, io, json, math, os, re, subprocess, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "site", "src", "data")
OUT = os.path.join(ROOT, "data", "tree-page")
TP = os.path.join(ROOT, "tools", "tree-page")
EXT = os.path.join(TP, "painted-lines.ext.html")
HOST = "lerena.defranceski.com"
ATLAS_CANDIDATES = [os.environ.get("RECORD_ATLAS", ""), os.path.expanduser("~/Projects/Family Projects/Record Atlas"),
                    os.path.join(os.path.dirname(ROOT), "Record Atlas")]
INPUTS = ["people.json"]
DEATH_TABLES = ("direct-line.tsv", "descent-spines.tsv", "death-notices-read.tsv", "lerena-juanico-children.tsv")   # the tables death_places() reads
COUNTRY_ONLY = {"Uruguay", "Argentina", "Italy", "South Africa"}   # drawn at the Atlas's place of that name: a country, not a town
FULLDATE = re.compile(r"^\d{4}-(?:\d{2}|[A-Z][a-z]{2})-\d{1,2}$")   # 1882-02-22 | 1950-Mar-19 | 1971-Jul-1 : a day is present, no approximation mark
PARTICLES = {"de", "del", "la", "las", "los", "y", "da", "das", "do", "dos", "van", "von", "di", "le"}

def jl(path): return json.load(io.open(path, encoding="utf-8"))
def run(args):
    print("$", " ".join(os.path.relpath(a, ROOT) if os.path.isabs(a) and a.startswith(ROOT) else a for a in args)); r = subprocess.run(args)
    if r.returncode: sys.exit(r.returncode)
def inputs_hash():
    h = hashlib.sha1()
    for n in INPUTS: h.update(io.open(os.path.join(DATA, n), "rb").read())
    for n in ("era-ground.tsv", "era-towns.tsv") + DEATH_TABLES: h.update(io.open(os.path.join(ROOT, "data", n), "rb").read())
    for n in ("tree-views.template.html", "painted-lines.ext.html", "gedcom_to_tree.py"): h.update(io.open(os.path.join(TP, n), "rb").read())
    h.update(io.open(os.path.abspath(__file__), "rb").read())
    pa = os.path.join(OUT, "place-additions.json")
    if os.path.exists(pa): h.update(io.open(pa, "rb").read())
    return h.hexdigest()[:16]
def atlas_path():
    for c in ATLAS_CANDIDATES:
        if c and os.path.exists(os.path.join(c, "data", "places.json")): return c
    sys.exit("Record Atlas checkout not found (set RECORD_ATLAS)")

def fold(s): return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()).strip()
def km(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

# ---------------------------------------------------------------- names
CAPS = re.compile(r"^[A-ZÁÉÍÓÚÑ]{2,}$")
def clean_name(name):
    n = re.sub(r"\([^)]*\)", " ", name or "")          # the register keeps a relative's name, a date or a note in brackets
    n = re.split(r"\s=\s", n)[0]                         # "Don Luis LERENA (the godfather) = probably Luis ..."
    n = re.sub(r"[\[\]]", "", n)
    return re.sub(r"\s+", " ", n).strip(" ,;")
def split_name(name):
    """given names, surname (the register writes the surname in capitals and a Spanish second surname in ordinary case straight after it)."""
    w = clean_name(name).split(" ")
    w = [x for x in w if x]
    idx = [i for i, x in enumerate(w) if CAPS.match(x) and x.lower() not in PARTICLES]
    if not idx:
        return " ".join(w[:-1]), (w[-1] if w else "")
    i = idx[0]
    if i == 0 and len(idx) > 1 and idx[1] == 1: i = 1                      # "ROQUE LARENA": the first capital word is a given name
    while i > 0 and w[i - 1].lower() in PARTICLES: i -= 1                  # "Juan Carlos DE LEON"
    sur = []
    for j, x in enumerate(w[i:]):
        sur.append(x.capitalize() if CAPS.match(x) and x.lower() not in PARTICLES else x)
    return " ".join(w[:i]), " ".join(sur)
def surname_word(name):
    """the word the colour follows: the first capitalised surname word."""
    w = clean_name(name).split(" ")
    idx = [i for i, x in enumerate(w) if CAPS.match(x) and x.lower() not in PARTICLES]
    if not idx: return fold(w[-1]) if w and w[-1] else ""
    i = idx[0]
    if i == 0 and len(idx) > 1 and idx[1] == 1: i = 1
    return w[i]

def catalogue(atlas):
    """form -> (family id, headline) from the Atlas surname catalogue, for the forms a record has shown to be that family's (same, attested, rule)."""
    d = jl(os.path.join(atlas, "data", "surname-families.json"))
    fam = {}
    for f in d["families"]:
        for m in f.get("members", []):
            if m.get("status") in ("same", "attested", "rule"):
                fam[unicodedata.normalize("NFC", m["form"]).lower()] = (f["id"], f.get("name") or f["id"])
    return fam

# ---------------------------------------------------------------- people.json -> a small GEDCOM
def gdate(v):
    v = "" if v is None else str(v).strip()
    return "" if v in ("-", "") else v

def circa(v):
    """the register writes an approximate year as 1875c or c.1812."""
    # not any "c": the month in 1994-Dec-21 is not "circa" (it marked every December date as an estimate until 30 November 2026)
    return bool(re.search(r"\d\s*c(?![a-z])|(?<![A-Za-z])c(?:irca|a)?\.?\s*\d{4}", str(v or ""), re.I))

# ---------------------------------------------------------------- which years are approximate
# Each entry is (the value in people.json the judgement was made on, why). A value that changes is judged afresh: an unlisted bare year is approximate.
EXACT_BIRTH_YEAR = {
    "anton-lerena": ("1952", "the J193 gives the birth date"),
    "antoinette-septima-lynette-lerena": ("1943", "born and died January 1943"),
    "infant-son-lerena": ("1932", "born and died May 1932"),
    "gilberto-lerena-salvanach": ("1878", "his military record: born 1878"),
    "enrique-carlos-lerena": ("1899", "military class of 1899"),
    "maria-adela-lerena-carniglia": ("1899", "baptised January 1900, born on the 15th of the year before"),
    "victorina-lerena": ("1908", "born 1908 in her marriage act and birth registration"),
    "s-lerena-rodriguez": ("1893", "born July 1893"),
    "simona-pereira": ("1883", "born in 1883, the day not known"),
    "mauricio-isidro-lerena-cespedes": ("1881", "baptised April 1882: born on the fourth of a month of the year before"),
    "auristela-josefa-cipriana-alvarez-fernandez": ("1826", "the baptism entry states the birth day or the age in days"),
    "maria-rosalia-gonzalez-fernandez": ("1826", "the baptism entry states the birth day or the age in days"),
    "juan-francisco-alvarez-fernandez": ("1829", "the baptism entry states the birth day or the age in days"),
    "juana-benigna-alvarez-fernandez": ("1832", "the baptism entry states the birth day or the age in days"),
    "francisco-maria-de-los-angeles-alvarez-fernandez": ("1833", "the baptism entry states the birth day or the age in days"),
    "jose-severino-alvarez-fernandez": ("1834", "the baptism entry states the birth day or the age in days"),
    "tomas-esteban-de-leon-gonzalez": ("1833", "the baptism entry states the birth day or the age in days"),
    "maria-claudina-de-la-luz-de-leon-gonzalez": ("1835", "the baptism entry states the birth day or the age in days"),
    "dolores-carmen-gonzalez": ("1898", "died June 1898 aged 22 days"),
    "bruno-arsenio-gonzalez": ("1885", "baptism: born in the month of October 1885"),
    "jesus-modesto-del-carmen-fernandez-lerena": ("1866", "the January 1866 baptism: born on the 14th of that month"),
    "pedro-avelino-amaro-lerena": ("1842", "baptised October 1842, born on the 24th of the month before"),
    "infant-lerena": ("1869", "three days old in 1869"),
    "infant-moratorio-lerena": ("1869", "newborn in 1869"),
    "infant-moratorio-lerena-2": ("1873", "newborn in 1873"),
    "idersio-lerena-araujo": ("1896", "born and died 1896"),
    "l-martina-lerena-casavalle": ("1906", "civil birth act of 4 July 1906"),
    "abdona-ignacia-lerena": ("1850", "died aged seven days in 1850"),
    "antonio-etcheberse": ("1873", "the 1906 marriage act: born 30 January 1873"),
    "margarita-medarda-del-corazon-de-jesus-lerena-pelaez": ("1859", "the June 1859 baptism states the birth day"),
    "catherine-mary-sophia-booyzen": ("1929", "Government Gazette 1971: born 25 March 1929"),
}
EXACT_DEATH_YEAR = {
    "sara-juanico-lenguas": ("1937", "the register states the year of death"),
    "john-walker-brailey": ("1900", "died 22 October 1900; death index, December quarter 1900"),
    "d-d-lerena": ("1942", "civil death act no. 104 of 18 July 1942"),
    "idersio-lerena-araujo": ("1896", "born and died 1896"),
    "j-lerena-cespedes": ("1918", "civil death act no. 24 of 25 April 1918"),
}
APPROX_BIRTH = {   # fuller than a year, and still not a date of birth
    "antonia-luisa-lerena-gonzalez": ("1819-05", "the month of the baptism"),
    "isabella-brailey": ("1841-01-01", "about 1841; the day is a placeholder"),
    "georgina-margaret-brailey": ("1850-07-01", "about July 1850"),
}
PLACEHOLDER_DAY = {   # the first of a month standing for a month, a quarter or a year: never published as a full date
    "isabella-brailey": "1841-01-01", "georgina-margaret-brailey": "1850-07-01", "margaret-hellen-walker-taylor": "1876-10-01",
    "irene-taylor": "1879-02-01", "horace-archibald-taylor": "1872-04-01",
}
def _listed(table, slug, v): return slug in table and table[slug][0] == v
def approx_birth(p):
    v, s = gdate(p.get("born")), p.get("slug")
    if not v: return False
    if circa(v) or _listed(APPROX_BIRTH, s, v): return True
    return bool(re.match(r"^\d{4}$", v)) and not _listed(EXACT_BIRTH_YEAR, s, v)
def approx_death(p):
    v, s = gdate(p.get("died")), p.get("slug")
    if not v: return False
    if circa(v): return True
    return bool(re.match(r"^\d{4}$", v)) and not _listed(EXACT_DEATH_YEAR, s, v)
def ged_date(v, approx):
    """the date as the GEDCOM carries it: an approximate one is «ABT» and the year."""
    m = re.search(r"(?<!\d)(1[0-9]{3}|20[0-9]{2})(?!\d)", v)
    return "ABT %s" % m.group(1) if approx and m else v

# ---------------------------------------------------------------- places of death
def table(name):
    rows = read_tsv(os.path.join(ROOT, "data", name))
    return [dict(zip(rows[0], r)) for r in rows[1:]]
def death_places(people):
    """slug -> the place of death as a table of this archive writes it. people.json holds none. WHICH ROW IS WHICH PERSON is said here by hand (the tables name
    people differently from the register, and the archive does not match names by normalising them); the place itself is read from the table, never typed here.
    The row's year of death must be the person's, or the build stops. Only a person in `people` (never living, never noindex) with a death recorded gets one."""
    def one(name, key, val):
        hit = [r for r in table(name) if r.get(key) == val]
        if len(hit) != 1: sys.exit("death place: data/%s has %d rows with %s = %r (expected one)" % (name, len(hit), key, val))
        return hit[0]
    found = {}
    for slug, name, key, val, col in (
            ("pablo-armando-lerena", "direct-line.tsv", "register", 'Pablo Armando LERENA (Robert Paul; "Bob")', "died_place"),
            ("mary-septima-taylor", "direct-line.tsv", "register", "Mary Septima TAYLOR", "died_place"),
            ("nuno-fernando-lerena", "direct-line.tsv", "register", "Nuno Fernando LERENA", "died_place"),
            ("avelino-lerena-fernandez", "descent-spines.tsv", "register", "Avelino LERENA Fernandez (son of Sancho)", "diedPlace")):
        r = one(name, key, val); found[slug] = (r.get(col), r.get("died"), name)
    col = "rogue_luis_armando_1518_73"   # the 1973 death notice
    found["roque-luis-armando-lerena"] = (one("death-notices-read.tsv", "field", "place_of_death").get(col),
                                          one("death-notices-read.tsv", "field", "date_of_death").get(col), "death-notices-read.tsv")
    # «1914-05-16, Montevideo, aged 41, ...»: the civil death registration. His brother Luis's row rests on a church burial entry, whose quoted words give no
    # place of death, so it is not read.
    r = one("lerena-juanico-children.tsv", "child", "Enrique"); bits = [x.strip() for x in r["died"].split(",")]
    found["enrique-lerena-juanico"] = (bits[1] if len(bits) > 1 else "", bits[0], "lerena-juanico-children.tsv")
    by = {p["slug"]: p for p in people}
    out = {}
    for slug, (place, when, name) in sorted(found.items()):
        p = by.get(slug)
        if not p or not gdate(p.get("died")): continue
        years = [re.findall(r"(?<!\d)(?:1[0-9]{3}|20[0-9]{2})(?!\d)", str(v or "")) for v in (when, p["died"])]
        if not place or place.strip() in ("", "-") or not years[0] or years[0][0] != years[1][0]:
            sys.exit("death place: data/%s does not give %s a place and the year of death people.json holds (%r, %r, %r)" % (name, slug, place, when, p["died"]))
        out[slug] = place.strip()
    return out

def drawable(people):
    """the people who may be drawn at all: dead on the archive's own reckoning (not living), with a page of their own (not noindex)."""
    return [p for p in people if not p.get("living") and not p.get("noindex") and p.get("slug")]

def edges(people, ids):
    """parent links (child -> {'father','mother'}) and spouse pairs, as the register draws them (not a link that rests only on a tree)."""
    par = collections.defaultdict(dict)
    sp = set()
    for p in people:
        s = p["slug"]
        for k in ("father", "mother"):
            n = p.get(k)
            if n and n.get("slug") in ids and n.get("via") != "tree" and s in ids: par[s].setdefault(k, n["slug"])
        for c in p.get("children") or []:
            if c.get("slug") in ids and c.get("via") != "tree" and s in ids:
                # the child's own father/mother field decides which; a child edge says only that this person is a parent
                q = c["slug"]
                if q not in par or s not in par[q].values():
                    par[q].setdefault("_unsexed", []); par[q]["_unsexed"].append(s)
        for n in p.get("spouses") or []:
            if n.get("slug") in ids and n.get("via") != "tree" and s in ids and n["slug"] != s: sp.add(tuple(sorted((s, n["slug"]))))
    return par, sp

def infer_sex(people, par):
    by = {p["slug"]: p for p in people}
    male, female = set(), set()
    for c, d in par.items():
        if d.get("father"): male.add(d["father"])
        if d.get("mother"): female.add(d["mother"])
    sex, how = {}, collections.Counter()
    for p in people:
        s = p["slug"]
        if s in male and s not in female: sex[s] = "M"; how["named as a father in the register"] += 1; continue
        if s in female and s not in male: sex[s] = "F"; how["named as a mother in the register"] += 1; continue
        nm = clean_name(p["name"]).split(" ")[0]
        if nm == "Don": sex[s] = "M"; how["the title Don in the register's name"] += 1; continue
        if nm in ("Dona", "Doña"): sex[s] = "F"; how["the title Dona in the register's name"] += 1; continue
    return sex, how

def write_ged(people, par, spouses, sex, died_at, path):
    ids = {p["slug"] for p in people}
    out = ["0 HEAD", "1 CHAR UTF-8"]
    fams, fam_of_child, fam_of_spouse = {}, {}, collections.defaultdict(list)
    def fam(h, w):
        k = (h or "", w or "")
        if k not in fams: fams[k] = "@F%d@" % (len(fams) + 1)
        return fams[k]
    for p in people:
        s = p["slug"]; d = par.get(s, {})
        f, m = d.get("father"), d.get("mother")
        extra = [x for x in d.get("_unsexed", []) if x not in (f, m)]
        for x in extra:                                                   # a parent the child's own fields do not name: by sex if known, else the free slot
            if sex.get(x) == "F" and not m: m = x
            elif sex.get(x) == "M" and not f: f = x
            elif not f and sex.get(x) != "F": f = x
            elif not m: m = x
        if f or m: fam_of_child[s] = fam(f, m)
    for a, b in sorted(spouses):
        h, w = a, b
        if (sex.get(a) == "F" and sex.get(b) != "F") or (sex.get(b) == "M" and sex.get(a) != "M"): h, w = b, a
        k = fam(h, w)
        for x in (a, b):
            if k not in fam_of_spouse[x]: fam_of_spouse[x].append(k)
    for p in people:
        s = p["slug"]; g, sur = split_name(p["name"])
        out += ["0 @%s@ INDI" % s, "1 NAME %s /%s/" % (g, sur)]
        if sex.get(s): out.append("1 SEX %s" % sex[s])
        b = gdate(p.get("born"))
        if b or p.get("birthplace") not in (None, "", "-"):
            out.append("1 BIRT")
            if b: out.append("2 DATE %s" % ged_date(b, approx_birth(p)))
            if p.get("birthplace") not in (None, "", "-"): out.append("2 PLAC %s" % p["birthplace"])
        dd = gdate(p.get("died"))
        if dd:
            out += ["1 DEAT", "2 DATE %s" % ged_date(dd, approx_death(p))]
            if s in died_at: out.append("2 PLAC %s" % died_at[s])   # a place of death only ever beside a death the register itself records: it never makes one
        if s in fam_of_child: out.append("1 FAMC %s" % fam_of_child[s])
        for fx in fam_of_spouse.get(s, []): out.append("1 FAMS %s" % fx)
    for (h, w), fx in fams.items():
        out.append("0 %s FAM" % fx)
        if h: out.append("1 HUSB @%s@" % h)
        if w: out.append("1 WIFE @%s@" % w)
        for cid, f in fam_of_child.items():
            if f == fx: out.append("1 CHIL @%s@" % cid)
    out.append("0 TRLR")
    io.open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")

# ---------------------------------------------------------------- places the archive has already placed
def read_tsv(path):
    rows = []
    for line in io.open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip(): continue
        rows.append(line.rstrip("\n").split("\t"))
    return rows

def seed_place_map(atlas, used):
    """Place strings this archive has already put on the ground. data/era-ground.tsv decided, for every birthplace string AS PRINTED in people.json, the town it
    belongs to (column 4) or REFUSED it (no town: a country, a continent, a bare name that is several places, a region the Atlas has no ring for); data/era-towns.tsv
    holds each town's point, written by hand. The country is the Atlas's own `geo.country_of` on the point, never a guess from the string; a Record Atlas
    place is linked only where it has the same name within 15 km and the same country."""
    sys.path.insert(0, os.path.join(atlas, "scripts")); import geo
    cj = jl(os.path.join(atlas, "data", "countries.json"))["countries"]
    pj = jl(os.path.join(atlas, "data", "places.json"))["places"]
    byname = collections.defaultdict(list)
    for x in pj:
        for nm in [x["name"]] + [n["n"].split(",")[0] for n in x.get("names", [])]: byname[fold(nm)].append(x)
    towns = {}
    for c in read_tsv(os.path.join(ROOT, "data", "era-towns.tsv")):
        if c[0] == "town" or len(c) < 4: continue
        towns[c[0]] = (float(c[1]), float(c[2]), c[3])
    pm_path = os.path.join(OUT, "place_map.json")
    pm = jl(pm_path) if os.path.exists(pm_path) else {}
    seeded, standin = 0, []
    for c in read_tsv(os.path.join(ROOT, "data", "era-ground.tsv")):
        if len(c) < 4 or c[0] == "place": continue
        raw, town = c[0], c[3].strip()
        if not town or town not in towns or (pm.get(raw) or {}).get("lat") is not None: continue
        lat, lon, how = towns[town]
        iso = geo.country_of(lat, lon)
        if not iso: continue
        plain = re.sub(r"\s*\(.*\)$", "", town)
        hit = next((x for x in byname.get(fold(plain), []) if x.get("country") == iso and km(lat, lon, x["lat"], x["lon"]) <= 15), None)
        pm[raw] = {"name": town, "lat": lat, "lon": lon, "country": cj.get(iso, {}).get("name", iso), "iso": iso, "atlas_id": hit["id"] if hit else None,
                   "how": "data/era-ground.tsv town and data/era-towns.tsv point (%s); country by the Atlas's geo.country_of" % how}
        if "stands for" in how: standin.append(raw)
        seeded += 1
    ap_ = os.path.join(OUT, "place-additions.json")
    if os.path.exists(ap_):
        for k, v in jl(ap_)["places"].items():
            if (pm.get(k) or {}).get("lat") is None: pm[k] = v; seeded += 1
    # last: a string neither era-ground.tsv nor the additions placed, that the Atlas names ONCE, in the country the string itself names. Never a string the
    # archive qualifies (presumed, probably, from a tree, a nationality): that is a guess already, and the page cannot carry the qualifier.
    QUAL = re.compile(r"presum|probabl|likely|perhaps|possibl|\btree|nationality|\?|=", re.I)
    atlas_ok = 0
    for k in sorted(used):
        if (pm.get(k) or {}).get("lat") is not None or QUAL.search(k): continue
        segs = [t.strip() for t in k.split(",")]
        cands = list({x["id"]: x for x in byname.get(fold(segs[0]), [])}.values())
        named = [c for c in cands if fold(cj.get(c["country"], {}).get("name", "")) in fold(k) or fold(c["country"]) == fold(segs[-1])]
        if len(cands) >= 1 and len(named) == 1:
            c = named[0]
            pm[k] = {"name": c["name"], "lat": c["lat"], "lon": c["lon"], "country": cj.get(c["country"], {}).get("name", c["country"]), "iso": c["country"],
                     "atlas_id": c["id"], "how": "the Record Atlas names it once, in the country the string names (the Atlas's own point)"}
            atlas_ok += 1
    standin = [k for k, v in pm.items() if "stands for" in (v.get("how") or "")]
    io.open(pm_path, "w", encoding="utf-8").write(json.dumps(pm, indent=1, ensure_ascii=False))
    print("place_map: %d place strings seeded (era-ground.tsv/era-towns.tsv and place-additions.json), %d from the Atlas by a unique, country-confirmed name" % (seeded, atlas_ok))
    return standin

CX = {}   # slug -> [dates of the corrections that name this person]; filled in build() from tools/corrections_who.py

def build(a):
    global CX
    os.makedirs(OUT, exist_ok=True)
    allp = jl(os.path.join(DATA, "people.json"))
    sys.path.insert(0, os.path.join(ROOT, "tools")); import corrections_who
    CX, _cxbad = corrections_who.by_person(allp)
    people = drawable(allp)
    ids = {p["slug"] for p in people}
    par, spouses = edges(people, ids)
    sex, sexhow = infer_sex(people, par)
    died_at = death_places(people)
    ged = os.path.join(OUT, "people.ged"); write_ged(people, par, spouses, sex, died_at, ged)
    io.open(os.path.join(OUT, "slugs.json"), "w", encoding="utf-8").write(json.dumps({s: s for s in ids}, ensure_ascii=False))
    atlas = atlas_path(); standin = seed_place_map(atlas, {p["birthplace"] for p in people if p.get("birthplace") not in (None, "", "-")})
    tree, pm = os.path.join(OUT, "tree.json"), os.path.join(OUT, "place_map.json")
    cmd = [sys.executable, os.path.join(TP, "gedcom_to_tree.py"), ged, "--out", tree, "--place-map", pm, "--atlas", atlas, "--living", "omit",
           "--lines", "8", "--slugs", os.path.join(OUT, "slugs.json"), "--title", "Roots & Routes",
           "--subtitle", "Explore the family tree ten ways: by generation, place, era and relationship. Click anyone and every view follows."]
    run(cmd)
    t = jl(tree)
    by = {p["slug"]: p for p in people}
    cat = catalogue(atlas)
    pmap = jl(pm)
    fam_of = {}
    for s, p in by.items():
        w = surname_word(p["name"]); k = unicodedata.normalize("NFC", w).lower()
        fam_of[s] = cat.get(k) or ("w:" + fold(w), w.capitalize())
    cnt = collections.Counter(fam_of[p["id"]][0] for p in t["people"])
    label = {fam_of[s][0]: fam_of[s][1] for s in fam_of}
    top = [k for k, _ in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))][:7]
    key_i = {k: i for i, k in enumerate(top)}
    for p in t["people"]:
        src = by[p["id"]]
        p["line"] = key_i.get(fam_of[p["id"]][0], 7)
        p["page"] = "/people/%s/" % p["id"]
        g, sur = split_name(src["name"]); p["given"] = g; p["sur"] = sur
        own = pmap.get(src.get("birthplace") or "")
        if not (own and own.get("lat") is not None and own.get("name")): p["bpe"] = True      # drawn at a relative's birth place; the page marks it with an asterisk
        # FULL DATES (bd, dd), for DEAD people only: this loop only ever sees the people drawable() let through (never living, never noindex) and the converter's
        # 110-year floor, so a living person never gets one. The string is people.json's own `born` / `died`, byte for byte, which is what the person page prints:
        # "1882-02-22" (the register's ISO form) or "1950-Mar-19" / "1971-Jul-1" (the death file's Y-Mon-D form). A year alone, a year-month, or an
        # approximate date ("1875c", "c.1812") is NOT a full date and gets no field: `by` / `dy` and the `bye` / `dya` flags already carry those.
        if FULLDATE.match(str(src.get("born") or "")) and not approx_birth(src) and PLACEHOLDER_DAY.get(p["id"]) != src["born"]: p["bd"] = src["born"]
        if FULLDATE.match(str(src.get("died") or "")) and not approx_death(src): p["dd"] = src["died"]
        # CORRECTIONS COUNT (cx): how many rows of data/corrections.tsv name this person in their hand-written `who` column. A COUNT ONLY, never
        # what a correction says; omitted when 0; only for people this loop draws (never living, never noindex). The person page prints the same number
        # from the same reading (tools/corrections_who.py), and check-corrections.py refuses a tree.json whose cx differs from it.
        if p["id"] in CX: p["cx"] = len(CX[p["id"]])
        if is_placeholder(src["name"]): p["placeholder"] = True
    t["lines"] = [{"sur": label[k], "host": HOST} for k in top] + [{"sur": "Other", "host": HOST}]
    t["meta"].update({"rowLabel": "Surname family", "lineLabel": "Surname family"})
    conflicts = drop_conflicts(t, tree)
    t["undrawn"], _und = undrawn_cards(allp, t, key_i, cat)
    rep_path = os.path.splitext(tree)[0] + ".report.json"
    rep = jl(rep_path)
    rep["adapter"] = {
        "people_in_register": len(allp), "living_not_drawn": sum(1 for p in allp if p.get("living")),
        "noindex_not_drawn": sum(1 for p in allp if p.get("noindex") and not p.get("living")),
        "offered_to_converter": len(people), "drawn": len(t["people"]),
        "not_drawn_possibly_living_or_undated_without_a_death": rep["living"],
        "not_drawn_no_birth_year_even_from_kin": len(people) - rep["living"] - rep["dropped_unplaced"] - rep["kept"],
        "not_drawn_no_place_of_their_own_or_a_relatives": rep["dropped_unplaced"],
        "drawn_at_a_relatives_birth_place": rep["placed_from_relative"], "bpe_flagged": sum(1 for p in t["people"] if p.get("bpe")),
        "drawn_at_a_country_only": sum(1 for p in t["people"] if p.get("bp") in COUNTRY_ONLY), "sex_from_the_register": len(sex), "sex_unknown_total": len(people) - len(sex),
        "sex_unknown_drawn": sum(1 for p in t["people"] if sex.get(p["id"]) is None), "sex_how": dict(sexhow),
        "people_with_a_circa_birth_year": sum(1 for p in t["people"] if p.get("bye")),
        "people_with_an_approximate_death_year": sum(1 for p in t["people"] if p.get("dya")),
        "death_places_read_from_the_archive_tables": len(died_at), "death_places_stated": sum(1 for p in t["people"] if p.get("dp")),
        "place_strings_standing_in_for_a_department_or_section": sorted(standin), "conflicts_not_drawn": conflicts,
        "undrawn_cards": len(t["undrawn"]), "undrawn_dead_unplaced": _und["dead, unplaced"], "undrawn_living_style": _und["living-style (name and family only)"],
        "in_tree_json_total": len(t["people"]) + len(t["undrawn"])}
    io.open(rep_path, "w", encoding="utf-8").write(json.dumps(rep, indent=1, ensure_ascii=False))
    io.open(tree, "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, separators=(",", ":")))

def is_placeholder(name):
    """A record that STANDS FOR somebody rather than naming them: an unnamed infant ("[infant] LERENA (unnamed; ...)"), a person known only by a household ("Josefa in
    Gilberto's 1895 household"), an "Unknown ..." stub. David (17 November 2026): they are research hotspots, so they are drawn and FLAGGED (`placeholder: true`), never hidden."""
    n = name or ""
    base = re.sub(r"\([^)]*\)", " ", n)     # only the NAME decides: a word in a bracketed note ("enslaved ... household") does not make a named person a stand-in
    return bool(re.match(r"\s*\[", n) or re.search(r"\bunnamed\b|\bunknown\b|\bhousehold\b|\bplaceholder\b", base, re.I))

def undrawn_cards(allp, t, key_i, cat):
    """EVERYONE THE ARCHIVE NAMES IS ON THE CANVAS (David, 17 November 2026, "if it's in the archive it must be shown"). The ten views draw only the dead people who can be placed
    and dated; everyone else who has a page of their own goes into tree.json's `undrawn`, which the page's views ignore and the Record Atlas Tree Canvas draws as an unplaced card.
      - a DEAD person the maps skip: an unplaced card with their details (given, sur, by/dy where the register holds a year, parent/spouse/child links, page, cx);
      - a LIVING person, and a person with NO DEATH recorded and born in the last 110 years: a living-style card, `living: true`, NAME AND FAMILY LINKS ONLY (no dates, no place,
        no page link, no cx). Their names are already public on their pages; this adds nothing about them.
    Even a `noindex` person is a living-style card (David, 17 November 2026, option A: everyone is shown, and /roots/view.html is noindex so a living name there is not findable). Links follow the register's own (never `via: tree`) and only to people who are themselves in tree.json."""
    drawn = {p["id"] for p in t["people"]}
    cand = [p for p in allp if p.get("slug") and p["slug"] not in drawn]
    ids = drawn | {p["slug"] for p in cand}
    allbyid = {p["slug"]: p for p in allp if p.get("slug")}
    par, kidsof, sp = collections.defaultdict(dict), collections.defaultdict(set), collections.defaultdict(set)
    def link(parent, child, role=None):
        if parent not in ids or child not in ids or parent == child: return
        kidsof[parent].add(child)
        d = par[child]
        if role and role not in d: d[role] = parent
        elif parent not in d.values(): d.setdefault("_free", []).append(parent)
    for p in allp:
        s = p.get("slug")
        if not s or s not in ids: continue
        for k in ("father", "mother"):
            n = p.get(k)
            if n and n.get("slug") and n.get("via") != "tree": link(n["slug"], s, k)
        for c in p.get("children") or []:
            if c.get("slug") and c.get("via") != "tree": link(s, c["slug"])
        for n in p.get("spouses") or []:
            if n.get("slug") in ids and n.get("via") != "tree" and n["slug"] != s: sp[s].add(n["slug"]); sp[n["slug"]].add(s)
    fathers = {d["father"] for d in par.values() if d.get("father")}; mothers = {d["mother"] for d in par.values() if d.get("mother")}
    def yr(v):
        m = re.search(r"(1[5-9]\d\d|20\d\d)", str(v or "")); return int(m.group(1)) if m else None
    out, kinds = [], collections.Counter()
    for p in sorted(cand, key=lambda q: q["slug"]):
        s = p["slug"]
        g, sur = split_name(p["name"])
        w = surname_word(p["name"]); k = unicodedata.normalize("NFC", w).lower()
        fam = (cat.get(k) or ("w:" + fold(w), w.capitalize()))[0]
        d = par.get(s, {}); f, m = d.get("father"), d.get("mother")
        for x in d.get("_free", []):
            if not f and x not in (m,) and x not in mothers: f = x
            elif not m and x != f: m = x
        nm = clean_name(p["name"]).split(" ")[0]
        sx = "m" if (s in fathers and s not in mothers) or nm == "Don" else "f" if (s in mothers and s not in fathers) or nm in ("Dona", "Doña") else "u"
        c = {"id": s, "sex": sx, "given": g, "sur": sur, "line": key_i.get(fam, 7),
             "father": f, "mother": m, "spouse": sorted(sp.get(s, ())), "kids": sorted(kidsof.get(s, ()))}
        b, dth = yr(p.get("born")), p.get("died")
        cautious = bool(p.get("living")) or bool(p.get("noindex")) or (not dth and b is not None and b >= datetime.date.today().year - 110)   # a noindex person (living, or an undated stub who may be) is name and family only
        if cautious:
            c["living"] = True
            kinds["living-style (name and family only)"] += 1
        else:
            c["unplaced"] = True
            if b is not None: c["by"] = b; c["bye"] = approx_birth(p)
            dy = yr(dth)
            if dy is not None:
                c["dy"] = dy; c["dye"] = bool(re.search(r"(?i)\baft(er)?\b", str(dth)))   # `dye` only for «after»; an approximate year is `dya`
                if approx_death(p): c["dya"] = True
            c["slug"] = s; c["page"] = "/people/%s/" % s
            # what the page's "Not drawn yet" list reads (name, why): why = year (no birth or death year at all) or place (a year but nothing to put on a map). A living-style card has neither.
            c["name"] = (g + " " + sur).strip() or clean_name(p["name"])
            c["why"] = "year" if (b is None and dy is None) else "place"
            if s in CX: c["cx"] = len(CX[s])
            kinds["dead, unplaced"] += 1
        if is_placeholder(p["name"]): c["placeholder"] = True
        out.append(c)
    return out, kinds

def drop_conflicts(t, tree):
    """A person whose recorded death comes before their birth, or more than 110 years after it, is not one life. They are not drawn, they are named in
    tree.report.json (conflicts) for the research to settle, and every relation to them is removed so the page stays symmetric."""
    bad = {p["id"] for p in t["people"] if p.get("dy") is not None and not 0 <= p["dy"] - p["by"] <= 110}
    if not bad: return 0
    rep_path = os.path.splitext(tree)[0] + ".report.json"; rep = jl(rep_path)
    rep["conflicts"] = [{"id": p["id"], "born": p["by"], "died": p["dy"]} for p in t["people"] if p["id"] in bad]
    t["people"] = [p for p in t["people"] if p["id"] not in bad]
    for p in t["people"]:
        for k in ("father", "mother"):
            if p.get(k) in bad: p[k] = None
        p["spouse"] = [x for x in p["spouse"] if x not in bad]; p["kids"] = [x for x in p["kids"] if x not in bad]
    if t.get("focus") in bad: t["focus"] = t["people"][0]["id"]
    io.open(rep_path, "w", encoding="utf-8").write(json.dumps(rep, indent=1, ensure_ascii=False))
    print("conflicts: %d people whose death is before their birth are not one life (died before born, or over 110 years) and are not drawn" % len(bad))
    return len(bad)

def write_roots_links(tree):
    """site/public/roots-links.json: the people Roots & Routes DRAWS (one id each)."""
    ids = sorted(p["id"] for p in jl(tree)["people"])
    out = {"note": "The people Roots & Routes draws, by person id. Made by tools/build-tree-page.py; do not edit by hand.", "people": ids}
    io.open(os.path.join(ROOT, "site", "public", "roots-links.json"), "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print("roots-links: %d people" % len(ids))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        try: have = jl(os.path.join(OUT, "tree.json"))["meta"]["inputs"]
        except Exception: print("tree page: not built yet. python3 tools/build-tree-page.py"); sys.exit(1)
        if have != inputs_hash(): print("tree page is STALE: the people, the era-ground files, the death-place tables, the place additions or the builder changed since it was built.\n  python3 tools/build-tree-page.py"); sys.exit(1)
        print("tree page is current"); return
    build(a)
    tree = os.path.join(OUT, "tree.json"); ad = os.path.join(OUT, "atlas-data.json"); page = os.path.join(OUT, "roots.html"); pm = os.path.join(OUT, "place_map.json")
    run([sys.executable, os.path.join(TP, "build_atlas_data.py"), "--atlas", atlas_path(), "--tree", tree, "--place-map", pm, "--out", ad])
    t = jl(tree); t["meta"]["inputs"] = inputs_hash()
    io.open(tree, "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, separators=(",", ":")))
    write_roots_links(tree)
    tpl = os.path.join(TP, "tree-views.template.html")
    run([sys.executable, os.path.join(TP, "build_page.py"), "--template", tpl, "--tree", tree, "--atlas-data", ad, "--out", page, "--ext", EXT])
    run([sys.executable, os.path.join(TP, "check_tree_page.py"), "--tree", tree, "--atlas-data", ad, "--page", page])

if __name__ == "__main__": main()
