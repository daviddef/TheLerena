#!/usr/bin/env python3
"""A person the living roster marks `initials` is written by initials on every page open to search engines.

data/living-roster.tsv, column `shown`. No name is typed into this file: it is read from the roster at run time. On each
built page that is not marked noindex, the name becomes initials and a link to the person's page becomes plain text,
because the address holds the name. Pages marked noindex are left as they are. Runs at the very end of the build: the
gates before it read the pages as astro wrote them.

  python3 tools/search-initials.py              # rewrite site/dist, then hold it
  python3 tools/search-initials.py --check      # hold it without rewriting
  python3 tools/search-initials.py --selftest   # on an invented person
"""
import html, pathlib, re, sys
import livingcheck as L

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "site" / "dist"
NOINDEX = re.compile(r"""<meta[^>]+name=["']robots["'][^>]*noindex""", re.I)


class Person:
    def __init__(self, name, slug):
        words = re.sub(r"\(.*?\)", " ", name).split()
        if len(words) < 2 or not slug:
            sys.exit("search-initials: a roster row marked `initials` needs a given name, a surname and a slug")
        givens, surname = words[:-1], re.escape(words[-1])
        self.slug = slug
        self.initials = "".join(w[0].upper() + "." for w in words)
        self.alias = "-".join(w[0].lower() for w in words)
        any_given = "(?:%s)" % "|".join(map(re.escape, givens))
        forms = [r"%s(?:\s+%s)*\s+%s" % (any_given, any_given, surname)]          # with the surname
        if len(givens) > 1:
            forms.append(r"%s(?:\s+%s)+" % (any_given, any_given))                # two given names
            forms += [re.escape(g) for g in givens[1:]]                           # a later given name on its own
        forms.append("".join(re.escape(g[0]) + r"\.\s?" for g in givens) + surname)
        # not after a slash or hyphen, so another site's address is never rewritten
        self.rx = re.compile(r"(?<![\w/-])(?:%s)(?![\w-])((?:'|’|&#39;|&#x27;)s\b)?(\.?)" % "|".join(forms), re.I)
        self.link = re.compile(r'<a\b[^>]*?\bhref="[^"]*/%s/[^"]*"[^>]*>(.*?)</a>' % re.escape(slug), re.S)

    def _sub(self, m):
        possessive, stop = m.group(1) or "", m.group(2)
        return self.initials + possessive + (stop if possessive else "")       # the initials end the sentence

    def rewrite(self, text):
        text = self.link.sub(r"<span>\1</span>", text)
        text = text.replace(self.slug, self.alias)                             # a bare address held as data
        return self.rx.sub(self._sub, text)

    def faults(self, text):
        seen = html.unescape(re.sub(r"<[^>]+>", " ", text))                    # a name split across tags
        return max(len(self.rx.findall(text)), len(self.rx.findall(seen))) + text.count(self.slug)


def selftest():
    p = Person("Ann Beatrix EXAMPLE", "ann-beatrix-example")
    cases = {
        '<a class="x" href="/people/ann-beatrix-example/"><b>Ann Beatrix EXAMPLE</b></a>': "<span><b>A.B.E.</b></span>",
        "Beatrix Example is here": "A.B.E. is here",
        "She is ANN BEATRIX EXAMPLE.": "She is A.B.E.",
        "Beatrix Example&#39;s name": "A.B.E.&#39;s name",
        "ask Ann Beatrix, then": "ask A.B.E., then",
        'data-hay="ann beatrix example "': 'data-hay="A.B.E. "',
        '["ann-beatrix-example"]': '["a-b-e"]',
        "the Example archive, Ann Other, https://x.test/beatrix/": "the Example archive, Ann Other, https://x.test/beatrix/",
    }
    bad = [k for k, v in cases.items() if p.rewrite(k) != v or p.faults(v)]
    if not p.faults("<i>Ann Beatrix</i> <b>Example</b>"):
        bad.append("split across tags")
    print("search-initials selftest:", "ok" if not bad else f"FAIL on {len(bad)}")
    return 1 if bad else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    people = [Person(r["name"], (r.get("slug") or "").strip()) for r in L.roster_rows(ROOT)
              if (r.get("shown") or "").strip() == "initials"]
    if not people:
        print("search-initials: FAIL - no roster row is marked `initials`; remove this step if that is intended")
        return 1
    pages, changed, bad = 0, 0, []
    for f in sorted(DIST.rglob("*")):
        if not f.is_file() or f.suffix not in {".html", ".json", ".xml", ".txt"}:
            continue
        text = f.read_text(encoding="utf-8", errors="surrogateescape")
        if f.suffix == ".html":
            if NOINDEX.search(text):
                continue
            pages += 1
            if "--check" not in sys.argv:
                new = text
                for p in people:
                    new = p.rewrite(new)
                if new != text:
                    f.write_text(new, encoding="utf-8", errors="surrogateescape")
                    text, changed = new, changed + 1
        n = sum(p.faults(text) for p in people)
        if n:
            bad.append(f"/{f.relative_to(DIST).as_posix()} ({n})")
    if not pages:
        print("search-initials: FAIL - no page open to search engines in site/dist")
        return 1
    if bad:
        print("search-initials: FAIL - a name or its address is still in a file search engines may list:")
        print("\n".join("  " + b for b in bad[:40]))
        return 1
    print(f"search-initials: ok - {pages} open pages read, {changed} rewritten, {len(people)} person(s) by initials")
    return 0


if __name__ == "__main__":
    sys.exit(main())
