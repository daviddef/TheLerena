#!/usr/bin/env python3
"""Passages of the public change log that are withheld (data/changes-withhold.tsv).

/changes/ prints every commit body word for word. A commit message cannot be rewritten without rewriting history, so a
passage that must not be on the site is replaced here: build-changes.py calls apply() on each commit, and the build runs
`--check`, which fails if the committed changes.json does not carry every replacement.

  python3 tools/changes_withhold.py --check     # gate
  python3 tools/changes_withhold.py --write     # apply to the committed changes.json without rebuilding it from git
"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = ROOT / "data" / "changes-withhold.tsv"
JSON = ROOT / "site" / "src" / "data" / "changes.json"


def rules():
    out = {}
    lines = [l for l in RULES.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    for line in lines[1:]:
        sha, first, last, repl, _why = line.split("\t")
        out.setdefault(sha, []).append((int(first), int(last), repl.split("¶")))
    for sha in out:
        out[sha].sort(reverse=True)      # bottom up, so earlier line numbers stay true
    return out


def apply(sha, body, table=None):
    """The body with this commit's withheld lines replaced. Applying twice changes nothing."""
    table = rules() if table is None else table
    todo = table.get(sha)
    if not todo or done(body, todo):
        return body
    lines = body.split("\n")
    for first, last, repl in todo:
        if last > len(lines) or first < 1 or first > last:
            sys.exit(f"changes-withhold: {sha} lines {first}-{last} are outside the body ({len(lines)} lines)")
        lines[first - 1:last] = repl
    return "\n".join(lines)


def done(body, todo):
    """Is every replacement of this commit already in place, at the position it lands on?"""
    lines = body.split("\n")
    shift = 0
    for first, last, repl in sorted(todo):
        at = first - 1 + shift
        if lines[at:at + len(repl)] != repl:
            return False
        shift += len(repl) - (last - first + 1)
    return True


def main():
    table = rules()
    data = json.loads(JSON.read_text(encoding="utf-8"))
    commits = {c["sha"]: c for d in data["days"] for c in d["commits"]}
    missing = sorted(set(table) - set(commits))
    if missing:
        sys.exit(f"changes-withhold: no such commit in changes.json: {', '.join(missing)}")
    if "--write" in sys.argv:
        for sha in table:
            commits[sha]["body"] = apply(sha, commits[sha]["body"], table)
        JSON.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    bad = sorted(s for s in table if not done(commits[s]["body"], table[s]))
    if bad:
        print(f"changes-withhold: FAIL - changes.json still prints withheld lines of {', '.join(bad)}")
        return 1
    print(f"changes-withhold: ok - {sum(map(len, table.values()))} passages withheld in {len(table)} commits")
    return 0


if __name__ == "__main__":
    sys.exit(main())
