#!/usr/bin/env python3
"""No DNA match is named. /dna/ and its data files promise it; this holds them to it.

A fault is a quoted, capitalised name standing within 80 characters before a centimorgan figure, in any tracked table,
data file or page. Plant-a-fault: python3 tools/check-dna-names.py --selftest
"""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAT = re.compile(r'(?:\\?"|“|&ldquo;)([A-Z][a-z]+(?:[ -][A-Z][A-Za-z\'-]+)*)(?:\\?"|”|&rdquo;)[^"\t\n]{0,80}?\b\d+(?:\.\d+)? ?cM\b')


def faults(text):
    return [m.group(1) for m in PAT.finditer(text)]


def main():
    if "--selftest" in sys.argv:
        planted = ['*** "Ann Example", Australia, 23.0 cM', '{"x": "\\"Example\\", UK, 15 cM"}']
        clean = ['A match in Australia, 23.0 cM', 'group "high confidence" and later 23 people']
        ok = all(faults(t) for t in planted) and not any(faults(t) for t in clean)
        print("check-dna-names selftest:", "ok" if ok else "FAIL")
        return 0 if ok else 1
    files = subprocess.run(["git", "ls-files", "data", "site/src", "notes", "README.md"], cwd=ROOT, capture_output=True,
                           text=True, check=True).stdout.splitlines()
    bad, seen = [], 0
    for f in files:
        p = ROOT / f
        if p.suffix not in {".tsv", ".json", ".astro", ".md", ".txt"} or not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        seen += 1
        for i, line in enumerate(text.split("\n"), 1):
            if faults(line):
                bad.append(f"{f}:{i} ({len(faults(line))})")
    if bad:
        print("check-dna-names: FAIL - a quoted name stands beside a centimorgan figure (name not repeated here):")
        print("\n".join("  " + b for b in bad))
        return 1
    print(f"check-dna-names: ok - {seen} files read, no DNA match named")
    return 0


if __name__ == "__main__":
    sys.exit(main())
