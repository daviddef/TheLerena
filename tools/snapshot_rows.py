#!/usr/bin/env python3
"""Make the snapshot rows for /snapshots/ from the picture data this archive already keeps.

    python3 tools/snapshot_rows.py            write site/src/data/snapshot-rows.json
    python3 tools/snapshot_rows.py --check    fail if the committed file is stale or a rule is broken

THE RULE. A row is made only for a picture that data/record-plates.json marks show:true (the family papers
/family-papers/ already publishes) AND that is a record page, an entry on one, an official document, a printed notice
or a headstone. Portraits, family photographs and private invitations are not records. A picture that names a person
who may be living is left out. Every show:true plate must be either in ROWS or in LEFT_OUT, so a new one cannot
arrive without somebody looking at it. The `hold` list in record-plates.json is never touched.

NOTHING IS WRITTEN AFRESH HERE. The title and the words under each picture are the ones in the DOCS list of
site/src/pages/family-papers.astro. The book and the place in it are taken from the archive's own readings of the same
paper (those captions, data/nuno-papers.tsv, data/pablo-papers.tsv, data/death-notice-1950.tsv, data/llorens-1872.tsv).
A picture is tied to a person only where site/src/data/person-documents.json already shows it on that person's page.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLATES = ROOT / "data" / "record-plates.json"
PAGE = ROOT / "site" / "src" / "pages" / "family-papers.astro"
DOCS_BY_PERSON = ROOT / "site" / "src" / "data" / "person-documents.json"
PEOPLE = ROOT / "site" / "src" / "data" / "people.json"
OUT = ROOT / "site" / "src" / "data" / "snapshot-rows.json"
IMAGES = ROOT / "site" / "public" / "docs"

MARRIAGES = "Duplicate original marriage registers, Cape and Transvaal"
CHURCH = "Church marriage papers"
ESTATE = "Robert Paul Lerena: death and estate papers, 1950"
CIVIL = "Nuno Fernando Lerena: civil certificates and identity card"
MEMORIAL = "Nuno Fernando Lerena: headstone and printed notice"
MARIST = "Marist Brothers, St Joseph's College, Rondebosch, 1936"
SAN_MIGUEL = "Libro de Bautismos, Parroquia de San Miguel, 1872"

# file stem: (book or holding, place in it). The order here is the order on the page.
ROWS = {
    "marriage-1911": (MARRIAGES, "Duplicate Original Register no. 7271, entry 160; St Dominic's, Wynberg, "
                                 "3 September 1911"),
    "marriage-roque-1936": (MARRIAGES, "Duplicate Original Marriage Register no. 14/1936; Catholic Church, Mayfair, "
                                       "Johannesburg, 21 September 1936"),
    "marriage-extract-1905-issued-1916": (CHURCH, "Extract from the Register of Marriages kept at St Dominic's "
                                                  "Catholic Church, Wynberg; certified 7 April 1916"),
    "marriage-church-register-signatures": (CHURCH, "A church marriage register page; the book and year are not "
                                                    "shown in the photograph, so the register is not identified"),
    "death-notice-1950": (ESTATE, "Death notice, estate 1847/50 (KAB MOOC 6/9/17017, Western Cape Archives); read "
                                  "from a photograph in the family's files"),
    "death-certificate-1950": (ESTATE, "Death certificate A 214036; registered at Wynberg, entry W612/50"),
    "birth-certificate-nuno-1924": (CIVIL, "Birth certificate A 042921 (abridged extract), entry 664/24, District "
                                           "Wynberg"),
    "marriage-certificate-nuno-1949": (CIVIL, "Abridged marriage certificate no. 616593, BMD 163; Johannesburg, "
                                              "15 January 1949"),
    "identity-card-nuno-1958": (CIVIL, "Identity card no. 331 406051 W; Pretoria"),
    "death-certificate-nuno-1971": (CIVIL, "Abridged death certificate A 243689, BMD 166, entry 581/71, District "
                                           "Germiston"),
    "gravestone-nuno-1971": (MEMORIAL, "Headstone; the cemetery is not shown in the photograph and is not "
                                       "established"),
    "saaf-notice-larry-1971": (MEMORIAL, "Newspaper 'Deaths' notice, July 1971; the newspaper and date are not on "
                                         "the cutting"),
    "marist-1936-june-november": (MARIST, "Testimonials of June and November 1936, Belmont Park; a photograph of a "
                                          "photocopied album page"),
    "marist-1936-october": (MARIST, "Testimonial of 1 October 1936, Belmont Park; a photograph of a photocopied "
                                    "album page"),
    "baptism-llorens-1872": (SAN_MIGUEL, "San Miguel Arcangel, Buenos Aires; baptism of 4 September 1872; from "
                                         "photographs sent by a researcher in Argentina"),
}

# published on /family-papers/, not a snapshot. One line each, no names.
LEFT_OUT = {
    "baptism-roque-1911": "a modern credit box on the picture names a person who may be living, with an address and "
                          "telephone number",
    "baptism-nuno-1924": "a modern credit box on the picture names a person who may be living, with an address and "
                         "telephone number",
    "mary-septima-colourised-c1890": "a portrait (a colourised crop), not a record",
    "taylor-group-c1890": "a family photograph, not a record",
    "wedding-invitation-nuno-1949": "a private invitation, not a record",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def captions():
    """stem -> (title, words) from the DOCS list the family papers page draws."""
    text = PAGE.read_text(encoding="utf-8")
    block = re.search(r"^const DOCS = \[\n(.*?)^\];", text, re.S | re.M)
    if not block:
        return {}
    s = r'"((?:[^"\\\n]|\\.)*)"'
    found = re.findall(r"\[\s*%s,\s*%s,\s*%s\s*\]" % (s, s, s), block.group(1))
    return {a: (json.loads('"%s"' % b), json.loads('"%s"' % c)) for a, b, c in found}


def build():
    problems, rows = [], []
    shown = {p["file"].rsplit(".", 1)[0]: p["file"] for p in read_json(PLATES)["plates"] if p.get("show") is True}
    words = captions()
    if not words:
        problems.append("no DOCS list found in %s" % PAGE.name)

    for stem in sorted(set(shown) - set(ROWS) - set(LEFT_OUT)):
        problems.append("%s is a published plate that is neither a row nor left out: look at it and decide" % stem)
    for stem in sorted((set(ROWS) | set(LEFT_OUT)) - set(shown)):
        problems.append("%s is listed here but record-plates.json does not show it" % stem)
    for stem in sorted(set(ROWS) & set(LEFT_OUT)):
        problems.append("%s is both a row and left out" % stem)

    people = {}
    for p in read_json(PEOPLE):
        people.setdefault(p["name"], []).append(p["slug"])
    ties = {}
    for name, docs in read_json(DOCS_BY_PERSON).items():
        for d in docs:
            if d["file"] not in ROWS:
                continue
            if len(people.get(name, [])) != 1:
                problems.append("%s: a person-documents.json entry does not match exactly one published person"
                                % d["file"])
                continue
            ties.setdefault(d["file"], []).append(people[name][0])

    for stem, (film, where) in ROWS.items():
        if stem not in shown:
            continue
        if stem not in words:
            problems.append("%s has no caption in the DOCS list" % stem)
            continue
        if not (IMAGES / shown[stem]).is_file():
            problems.append("%s: the picture is not in site/public/docs" % stem)
            continue
        title, says = words[stem]
        # who handed a paper in is not something the page of the record says
        says = re.sub(r"\s*Supplied by [^.]*\.\s*$", "", says)
        rows.append({"id": stem, "entry": "", "page": "/docs/" + shown[stem], "title": title, "film": film,
                     "where": where, "view": "", "says": says, "slugs": ties.get(stem, []), "captured": "",
                     "note": ""})
    return rows, problems


def main(argv):
    rows, problems = build()
    if problems:
        for p in problems:
            print("snapshot rows: " + p)
        return 1
    text = json.dumps(rows, ensure_ascii=False, indent=1) + "\n"
    if "--check" in argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("snapshot rows: %s is stale; run python3 tools/snapshot_rows.py" % OUT.relative_to(ROOT))
            return 1
    else:
        OUT.write_text(text, encoding="utf-8")
    print("snapshot rows: %d record pictures, %d published pictures left out" % (len(rows), len(LEFT_OUT)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
