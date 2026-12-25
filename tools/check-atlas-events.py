#!/usr/bin/env python3
"""site/src/data/atlas-events.json is the Record Atlas's dated mass-death events, in full, for the events this archive's places touch
(the input of «What was happening around them» on a person's page). The Kit's tool builds it from the Roots & Routes slice and the Atlas:

    python3 site/node_modules/@daviddef/archive-kit/kit/tools/build_atlas_events.py --slice data/tree-page/atlas-data.json \\
        --out site/src/data/atlas-events.json            (needs the Record Atlas checkout, read-only)

This check runs in the build. With the Atlas checkout present it is the Kit's own `--check` (the file is exactly what the slice and the
Atlas give). Without it (CI has no Atlas) it is the part that can be proved from what is committed: every event the slice says touches a
place has an entry, and no entry is left that no place names. Either way a changed slice or a stale file fails here, not on a page.
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLICE = os.path.join(ROOT, "data", "tree-page", "atlas-data.json")
OUT = os.path.join(ROOT, "site", "src", "data", "atlas-events.json")
TOOL = os.path.join(ROOT, "site", "node_modules", "@daviddef", "archive-kit", "kit", "tools", "build_atlas_events.py")
CANDIDATES = [os.environ.get("RECORD_ATLAS", ""), os.path.expanduser("~/Projects/Family Projects/Record Atlas"),
              "/Volumes/DJ - Crucial - 4TB-SSD/Claude Projects/Family Projects/Record Atlas"]


def main():
    atlas = next((c for c in CANDIDATES if c and os.path.exists(os.path.join(c, "data", "mass-death-events.json"))), None)
    if atlas:
        return subprocess.call([sys.executable, TOOL, "--slice", SLICE, "--out", OUT, "--atlas", atlas, "--check"])
    sl = json.load(open(SLICE, encoding="utf-8"))
    want = {i for p in sl["places"] for i in p.get("ev", [])}
    have = set(json.load(open(OUT, encoding="utf-8")))
    short, extra = sorted(want - have), sorted(have - want)
    if short or extra:
        print("check-atlas-events: FAIL (offline, no Atlas checkout). missing %s; no place names %s. Run build_atlas_events.py." % (short, extra))
        return 1
    print("check-atlas-events: ok, offline (no Atlas checkout): %d events, every one a place names, none missing" % len(have))
    return 0


if __name__ == "__main__":
    sys.exit(main())
