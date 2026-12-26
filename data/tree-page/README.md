# Roots & Routes (the tree page)

Ten views of every person in the register who has died and has a page of their own: hourglass, fan, whole-tree and close-family maps, Atlas map, movements,
kinship, place lanes, eras, lifespans, an Orphans tab, a Surnames view and the five animated views (Night sky, Ink ledger, Household, Generations, Where they
lived). **The page itself was removed on 23 November 2026** (David: "roots and routes, remove it"; the Tree Canvas on recordatlas.org replaced it): `/roots/` is now a redirect to `/trees/`. What stays is the viewer served bare at `/roots/view.html` for the frames on the person pages (`PersonRootsViews`, a local copy of the kit's component without its "Open Roots & Routes" link: see below), and `tree.json` and `atlas-data.json`, which the Record Atlas Tree Canvas reads.

| File | What it is | Edit by hand? |
|---|---|---|
| `tree.json` | people, parent links, years, places | no, generated |
| `place_map.json` | each place string with coordinates, country and Record Atlas id | no, generated (see below) |
| `place-additions.json` | place strings decided by hand, each with its reason | yes, with a reason |
| `atlas-data.json` | the Record Atlas slice: outlines, regimes, flags, events, collections | no, generated |
| `roots.html` | the viewer, whole, served bare at `/roots/view.html` for the person-page frames (`roots.embed.html`, the fragment the `/roots/` page used, is no longer made) | no, generated |
| `tree.report.json` | counts, `unresolved_places`, and an `adapter` block with every number below | read it |
| `people.ged`, `slugs.json` | intermediates, not committed (`.gitignore`); a raw GEDCOM is never published | no |

## Rebuild

```bash
python3 tools/build-tree-page.py           # rebuild everything and run the page's own checks
python3 tools/build-tree-page.py --check   # exit 1 if the page is older than the data it was built from
```

Needs the Record Atlas checkout (`RECORD_ATLAS`, default `~/Projects/Family Projects/Record Atlas`), read only. The skill's scripts are vendored in
`tools/tree-page/` (the family-tree-page skill 1.7.5; the template keeps this archive's own "Not drawn yet" filter, and a link from an undrawn person's panel to their page), so CI and other sessions do not depend on `~/.claude`.

## What is and is not on the page

- **Who.** `site/src/data/people.json`, minus every person marked `living` or `noindex` (nobody is drawn who has no page of their own). The converter then adds its
  own floor: nobody with no death recorded and a birth year in the last 110 years, or none at all, is drawn. A link that rests only on a tree (`via: tree`) is not followed.
- **Years.** An approximate year and a year worked out from a parent, child or spouse are flagged on the page ("c. 1875"): `bye` for a birth, `dya` for a death, in `people` and in `undrawn`.
  `dye` means only that no year of death is recorded (or "after"); such a death shows "1809–?". **A bare year is approximate unless it is listed** in `EXACT_BIRTH_YEAR` / `EXACT_DEATH_YEAR`
  in `tools/build-tree-page.py` with the record that states it (the register's bare years are mostly census ages, indexes and passenger lists). So are the circa years, the dates in
  `APPROX_BIRTH`, and any new bare year until somebody reads its record and lists it.
- **Places of death are stated only where a table of this archive records one.** `people.json` holds none. `death_places()` in the builder reads six, from `data/direct-line.tsv`,
  `data/descent-spines.tsv`, `data/death-notices-read.tsv` and `data/lerena-juanico-children.tsv`; which row is which person is written there by hand, and the build stops if a row
  goes missing or its year of death stops matching. Everyone else drawn has `dpu: true` and no `dp`: never the birth place, a burial place or a residence in its stead. Death places
  written only in a register note are not read. (Luis LERENA's row, 1897, is left out: it rests on a church burial entry whose quoted words give no place of death.)
- **Places are never guessed.** The register gives a person one place, the birthplace as printed (`where found` is the search that produced the person, not a residence). A birth place string is placed where `data/era-ground.tsv` put it (its town, at that town's point in `data/era-towns.tsv`, the country from the Atlas's `geo.country_of`); a string
  era-ground refused is left unresolved, except where `place-additions.json` decides it (with its reason, at the Atlas's own point) or the Atlas names it once in the country the string
  itself names. A string the archive qualifies (presumed, probably, from a tree) is never placed. Where era-towns.tsv's point stands for a department or section, the page says the
  department's town or the department (`how` in `place_map.json`). A person whose own place is not resolved is drawn at a parent's, spouse's or child's birth place, or not drawn.
- **Full dates, `bd` and `dd` (added 16 November 2026).** Optional per-person strings in `tree.json`, for the DEAD people the page draws only (a living person is never drawn, so never carries one).
  The value is `people.json`'s own `born` / `died`, byte for byte, which is the string the person page prints: `"1882-02-22"` (`YYYY-MM-DD`, the register) or `"1950-Mar-19"` / `"1971-Jul-1"`
  (`YYYY-Mon-D`, English month abbreviation, day not zero-padded, the death file). The field is present only when a day is known: a year alone, a year-month and an approximate date
  (`1875c`, `c.1812`, or a first-of-the-month day listed in `PLACEHOLDER_DAY`) get no field, and `by` / `dy` with the `bye` / `dya` flags carry those. So `dd` is rarer than `bd` (most deaths are a year). Regex: `^\d{4}-(?:\d{2}|[A-Z][a-z]{2})-\d{1,2}$`.

- **Corrections count, `cx` (added 16 November 2026).** Optional per-person integer >= 1 in `tree.json`: the number of rows of this archive's `data/corrections.tsv` that name the person in its hand-written `who` column (person slugs, `;`-separated, set only where the correction is plainly about that person; nothing is derived from the free text). A COUNT ONLY, never what a correction says; omitted when 0; only for the people the page draws (never living, held-out or noindex). The person page prints the same number from the same reading (`tools/corrections_who.py`, `site/src/data/corrections-by-person.json`), with each date linked to `/corrections/#c-<date>`, and `tools/check-corrections.py` fails the build if `cx`, the page data and the column disagree. Link target for the pencil mark: `/corrections/`.

- **`undrawn` (added 17 November 2026; David: "if it's in the archive it must be shown").** A top-level array, read by the Record Atlas Tree Canvas and IGNORED by this page's own ten views: every person who has a page of their own (never `noindex`) and is not in `people`. Two kinds, built by `undrawn_cards()` in `tools/build-tree-page.py`:
  - a DEAD person the maps skip (undated, unplaced, index-only): `{id, sex, given, sur, line, father, mother, spouse, kids, unplaced: true, slug, page, name, why}` (`name` and `why` are what this page's "Not drawn yet" list reads: `why` is `year` when the register holds no year at all, else `place`; the list shows only rows that are not `living` and have a `page`, each opening a panel that links to its own page) plus `by`/`bye` and `dy`/`dye` (and `dya` for an approximate year of death) where the register holds a year, and `cx` where corrections name them;
  - a LIVING person, or a person with NO DEATH recorded and born in the last 110 years: a living-style card `{id, sex, given, sur, line, father, mother, spouse, kids, living: true}`, NAME AND FAMILY LINKS ONLY (no dates, no place, no page link, no cx). `check-corrections.py` fails the build if one carries more.
  Links follow the register's own (never `via: tree`) and only to people who are themselves in `people` or `undrawn`. A `noindex` person (the two living people and an undated stub whose pages are kept out of search engines) is also a living-style card: name and family links only. BECAUSE THIS FILE NOW NAMES LIVING PEOPLE, `/roots/view.html` IS `noindex` (and so out of the sitemap); `check-corrections.py` fails the build if a living-style card exists and either is not.
- **`placeholder: true`** (on `people` or `undrawn` entries) marks a record that stands for somebody rather than naming them: an unnamed infant (`[infant] ...`), a person known only by a household ("Josefa in Gilberto's 1895 household"), an "Unknown ..." stub. They are drawn and flagged, never hidden (research hotspots, David, 17 November 2026). Only the name decides (a note in brackets does not).
- **Colour** is the surname family in the Record Atlas catalogue (`data/surname-families.json`, read at build, never copied); a surname the catalogue does not hold is its own colour.
- **Sex** is not held by the register and is never inferred from a name: it is taken only from a father/mother role or a title (Don, Dona); everyone else is `u` and the viewer uses neutral words. `adapter.sex_unknown_drawn` says how many. A person placed at a relative's birth place has `bpe` and the page marks it with an asterisk.
- **Two lives that cannot be one** (died before born, or over 110 years) are not drawn and are listed under `conflicts`.

## The person page

`site/src/pages/people/[slug].astro` is the kit's `PersonPage`. A page whose story has anything to tell (a named parent or grandparent, a brother or sister, a child, or a note over 160
characters) is in **story mode**: the family is the first stop of the story (`site/src/lib/storyfam.js` shapes `people.json` for the kit's `familyOf`), the note is one card, word for
word, and `PersonRootsViews` ("Where they lived, and what is still missing") is in the `where` slot for every person in `site/public/roots-links.json` (the people this page draws). A page
with nothing to tell stays a chart; a living page is never in story mode. This archive writes emphasis as `***`, not as a `**bold lead**`, so `chaptersOf` cuts each note into one card.
