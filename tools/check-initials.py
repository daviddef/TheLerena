#!/usr/bin/env python3
"""One living person is written by initials, not by name, on the pages listed here.

The change log is built from commit messages, which cannot be rewritten, so build-changes.py passes each one through
initials(). Everything else is written by initials at the source, and this gate reads the built pages to hold it.

  python3 tools/check-initials.py              # gate, after astro build
  python3 tools/check-initials.py --write      # apply to the committed changes.json without rebuilding it from git
  python3 tools/check-initials.py --selftest
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "site" / "dist"
JSON = ROOT / "site" / "src" / "data" / "changes.json"
PAGES = ("changes", "corrections", "dna", "family-papers", "whats-new", "worklist")
INITIALS = "C.A.L."

# The given name with whatever middle name and surname follow it, even across a line break. A page address
# (/people/<slug>/) is not a mention, so a name that runs on with a hyphen or underscore is left alone.
NAME = re.compile(r"\bCheryl(?![-_])(?:\s+Anne?\b)?(?:\s+(?:Lerena|Defranceski|Luwinski)\b)?(['’][sS]\b)?([\"”]?[.,;:]?)", re.I)


def _sub(m):
    possessive, punct = m.group(1) or "", m.group(2)
    if punct.startswith(".") and not possessive:
        punct = punct[1:]                            # the last full stop of the initials ends the sentence
    return INITIALS + possessive + punct + "\n" * m.group(0).count("\n")      # line count is kept


def initials(text):
    return NAME.sub(_sub, text)


def selftest():
    cases = {
        "Cheryl Anne LERENA is": "C.A.L. is",
        "CHERYL ANN LERENA, minor": "C.A.L., minor",
        "by Cheryl Defranceski from": "by C.A.L. from",
        "FROM CHERYL'S letters": "FROM C.A.L.'S letters",
        "names Cheryl.": "names C.A.L.",
        'writes "Cheryl Anne\nLerena" and': 'writes "C.A.L."\n and',
        "spine is Cheryl\nAnne, living": "spine is C.A.L.,\n living",
        "/people/cheryl-anne-lerena/": "/people/cheryl-anne-lerena/",
    }
    bad = [k for k, v in cases.items() if initials(k) != v or initials(v) != v]
    print("check-initials selftest:", "ok" if not bad else f"FAIL on {len(bad)} of {len(cases)}")
    return 1 if bad else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if "--write" in sys.argv:
        data = json.loads(JSON.read_text(encoding="utf-8"))
        for day in data["days"]:
            for c in day["commits"]:
                c["subject"], c["body"] = initials(c["subject"]), initials(c["body"])
        JSON.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return 0
    bad, read = [], 0
    for page in PAGES:
        p = DIST / page / "index.html"
        if not p.is_file():
            bad.append(f"/{page}/ is not in the build")
            continue
        read += 1
        html = re.sub(r"<[^>]*>", lambda m: m.group(0) if NAME.search(m.group(0)) else " ",
                      p.read_text(encoding="utf-8", errors="replace"))
        n = len(NAME.findall(html))
        if n:
            bad.append(f"/{page}/ writes the name {n} time(s)")
    if bad:
        print(f"check-initials: FAIL - write {INITIALS} on these pages:")
        print("\n".join("  " + b for b in bad))
        return 1
    print(f"check-initials: ok - {read} pages read, initials only")
    return 0


if __name__ == "__main__":
    sys.exit(main())
