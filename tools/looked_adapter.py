# -*- coding: utf-8 -*-
"""Lerena's adapter for the Archive Kit's tools/build_looked.py («Where we have looked», the #looked section of a person page).

    python3 site/node_modules/@daviddef/archive-kit/kit/tools/build_looked.py --root . --adapter tools/looked_adapter.py     (needs the Record Atlas checkout, read-only)

What it reads: site/src/data/searched.json (a list; each row {src, what, when, outcome, tags[], url, waypoint, ...}), site/src/data/people.json (surname
and the places in `birthplace`, `where` and `place`), site/src/data/families.json (the surname families), data/tree-page/atlas-data.json and
place_map.json (the Atlas volumes by place). Lerena's register already writes the Kit's own outcome words (yield, nothing, pending, blocked), so there
is nothing to translate; the two rows with no outcome (the file's note row and one row whose outcome is the word «null») are not a search and are not
shown. `partial` is not a word this register uses.

THE LIVING GUARD. A register row whose text names a living person is refused. Who is living is this archive's own reckoning, not a list kept here:
  1. the off-repository living list tools/run-autolink.py writes ($AUTOLINK_LIVING, else ~/.local/state/lerena/autolink-living.json, names only, built
     from tools/livingcheck.py, the independent reckoning every living gate here uses, plus the held-out people), and
  2. every person site/src/data/people.json itself marks `living`.
Both are read here ONLY to refuse a row; neither is published, and neither is an INPUT the build hashes (CI cannot see the first). If the first is
absent the adapter says so and builds with the second alone, which is NOT the full guard: do not publish such a build.

«nothing» is only ever drawn as «looked, nothing found» where the Atlas catalogue's `cover` would exit 0 for the spellings the row itself names; otherwise
the Kit draws it «not under every spelling» or «unknown».
"""
import io, json, os

OUT = "site/src/data/looked.json"
INPUTS = ["site/src/data/searched.json", "site/src/data/people.json", "site/src/data/families.json",
          "data/tree-page/atlas-data.json", "data/tree-page/place_map.json"]
PLACE_ALIAS = {}
NOT_WANTED = ()
_OUTCOMES = {"yield", "nothing", "partial", "blocked", "pending"}


def _jl(root, rel):
    with io.open(os.path.join(root, rel), encoding="utf-8") as fh:
        return json.load(fh)


def _living_names(root, people):
    names = []
    path = os.environ.get("AUTOLINK_LIVING") or os.path.join(os.path.expanduser("~"), ".local", "state", "lerena", "autolink-living.json")
    if os.path.exists(path):
        with io.open(path, encoding="utf-8") as fh:
            names += [n for n in (json.load(fh).get("names") or []) if isinstance(n, str)]
    else:
        print("  NOTE  the off-repository living list (%s) is not here: only the people.json `living` flags guard the rows; do not publish this build" % path)
    names += [p["name"] for p in people if p.get("living") is True and p.get("name")]
    return sorted(set(names))


def load(root):
    P = _jl(root, "site/src/data/people.json")
    people = []
    for p in P:
        places = [p.get(k) for k in ("birthplace", "where", "place")]
        people.append({"surname": p.get("surname") or "", "places": [x for x in places if x and str(x).strip() not in ("-", "—")]})
    rows = []
    for r in _jl(root, "site/src/data/searched.json"):
        if r.get("outcome") not in _OUTCOMES or not r.get("src"):
            continue
        rows.append({"src": r.get("src") or "", "what": r.get("what") or "", "when": r.get("when") or "", "outcome": r["outcome"],
                     "tags": [str(t) for t in (r.get("tags") or [])], "url": r.get("url") or "", "waypoint": r.get("waypoint") or "",
                     "key": r.get("key") or ""})
    fams = [{"slug": f["slug"], "label": f.get("name") or f["slug"]} for f in _jl(root, "site/src/data/families.json") if f.get("slug")]
    return {"rows": rows, "holdings": [], "people": people, "families": fams, "living_names": _living_names(root, P),
            "atlas_places": _jl(root, "data/tree-page/atlas-data.json")["places"], "place_map": _jl(root, "data/tree-page/place_map.json")}
