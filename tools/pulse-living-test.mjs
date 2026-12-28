#!/usr/bin/env node
/* A living person never shows on /whats-new/: not in the people strip, the was / now chips, a row's "found for" list or the Atom feed.
   (What's new v3, 28 December 2026.)   Run from site/ (the build does):   node ../tools/pulse-living-test.mjs
   Two parts. (1) A MADE-UP fixture (invented people, nobody real) proves the wiring can catch a leak: the positive control shows the fixture
   person DOES appear when the guard is left off, so a pass is not an empty pass. (2) The archive's REAL people file, searched log and corrections go
   through the same code and nobody it withholds may appear; it prints counts only, never a name. Needs no network and no build. */
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL, fileURLToPath } from "node:url";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "site");
const kit = (f) => import(pathToFileURL(path.join(SITE, "node_modules/@daviddef/archive-kit/kit/lib", f)).href);
const { buildPulse } = await kit("pulse.js");
const W = await kit("wn.js");
const { cutoffYear } = await kit("person.js");
const { livingGuardOf, withheld } = await import(pathToFileURL(path.join(SITE, "src/lib/living-guard.js")).href);

let fails = 0, n = 0;
const t = (name, ok) => { n++; if (!ok) { fails++; console.error("  FAIL  " + name); } };

const TODAY = "2026-12-20";
const day = (k) => new Date(Date.UTC(2026, 11, 20 - k)).toISOString().slice(0, 10);
const feedOf = (p) => W.atomFeed(
  W.feedEntries(p, { guard: p.guard, at: (e) => "https://x.test/whats-new/#d" + e.iso }),
  { site: "https://x.test/", title: "T", self: "https://x.test/whats-new.atom", page: "https://x.test/whats-new/" });
const stripOf = (p) => W.peopleOf(p.entries, p.guard);

/* ---- 1. the made-up fixture ---- */
const FIX = [
  { slug: "zed-fixture-1990", name: "Zed Fixture", living: true },        // a living person: a named-only page
  { slug: "quill-fixture-1950", name: "Quill Fixture", noindex: true },    // held out of publication
  { slug: "olive-fixture-1850", name: "Olive Fixture", born: "1850", died: "1920" }, // dead, published
  { slug: "ann-fixture-1860", name: "Ann Fixture", born: "1860", died: "1930" },
];
const CUT = cutoffYear();
t("the living line is the kit's (this year minus 80)", CUT === new Date().getFullYear() - 80 && CUT > 1900);
const guardArg = livingGuardOf(FIX, CUT);
t("guard: paths come from the people file", JSON.stringify(guardArg.paths) === JSON.stringify(["/people/zed-fixture-1990/", "/people/quill-fixture-1950/"]));
t("guard: names come from the people file", JSON.stringify(guardArg.names) === JSON.stringify(["Zed Fixture", "Quill Fixture"]));
t("guard: a dead, published person is not withheld", !withheld(FIX[2]) && !withheld({ slug: "x", living: false }) && !withheld({ living: true }));

const Z = ["/people/zed-fixture-1990/", "Zed Fixture"], Q = ["/people/quill-fixture-1950/", "Quill Fixture"], O = ["/people/olive-fixture-1850/", "Olive Fixture (d. 1920)"], A = ["/people/ann-fixture-1860/", "Ann Fixture"];
const row = (k, o) => ({ when: day(k), src: "Register " + k, what: "a baptism read", outcome: "found", ...o });
const searched = [
  row(1, { for: [Z, O] }),
  row(2, { for: [Q, A] }),
  row(3, { for: [[Z[0], "Zed Fixture (son of Quill Fixture)"]] }),
  row(4, { what: "Zed Fixture seen at the registry", for: [A] }),
];
const corrections = [
  { when: day(1), what: "the tree gave one year, the register another", wasChip: "the tree says 1887", nowChip: "the register says 1888" },
  { when: day(2), what: "a name chip", wasChip: "Zed Fixture, b. 1990", nowChip: "the register says Ann" },
  { when: day(3), what: "a year chip on or after the line", wasChip: "b. 1962", nowChip: "d. 2001" },
];
const guarded = buildPulse({ searched, corrections, today: TODAY, living: guardArg });
const open = buildPulse({ searched, corrections, today: TODAY });
const J = JSON.stringify;
const secret = /zed fixture|quill fixture|zed-fixture|quill-fixture/i;

t("positive control: with no guard the made-up living person IS in the strip", J(stripOf(open)).includes("zed-fixture-1990") && J(stripOf(open)).includes("quill-fixture-1950"));
t("positive control: with no guard the made-up living person IS in the feed", secret.test(feedOf(open)) || /zed-fixture|Zed Fixture/.test(J(open.entries)));
t("strip: no living or held-out person", !secret.test(J(stripOf(guarded))));
t("strip: the dead, published people stay", J(stripOf(guarded)).includes("olive-fixture-1850") && J(stripOf(guarded)).includes("ann-fixture-1860"));
t("rows: no 'found for' link to a withheld person", !secret.test(J(guarded.entries.map((e) => e.people))));
t("feed: no living or held-out person (name, slug or text)", !secret.test(feedOf(guarded)));
t("feed: the row that only mentioned a living name is still there, with the name withheld", /Register 4/.test(feedOf(guarded)));
const chips = guarded.entries.filter((e) => e.kind === "corrected").map((e) => [e.head, e.wasChip, e.nowChip]);
t("chips: a chip naming a living person is dropped, with its partner", chips.find((c) => c[0] === "a name chip").slice(1).every((x) => x === ""));
t("chips: a year on or after the line is dropped, with its partner", chips.find((c) => c[0] === "a year chip on or after the line").slice(1).every((x) => x === ""));
t("chips: an ordinary pair is kept", chips.find((c) => c[0] === "the tree gave one year, the register another")[1] === "the tree says 1887");
t("the guard asked again for a hand-made entry list", !secret.test(J(W.peopleOf(open.entries, guarded.guard))));

/* ---- 2. the real archive, counts only ---- */
const read = (f) => JSON.parse(fs.readFileSync(path.join(SITE, "src/data", f), "utf8"));
const people = read("people.json");
const real = livingGuardOf(people, CUT);
const flagged = people.filter((p) => p.living === true || p.noindex).length;
t(`real: the guard holds every living or noindex person (${flagged}), a guard of none would prove nothing`, flagged > 0 && real.paths.length === flagged);
const rp = buildPulse({ searched: read("searched.json"), corrections: read("corrections.json"), worklist: read("worklist.json"), counts: { people: people.length }, today: TODAY, living: real });
const feed = feedOf(rp), strip = J(stripOf(rp)).toLowerCase(), feedL = feed.toLowerCase();
let leaks = 0;
for (const p of people.filter(withheld)) {
  if (strip.includes(`/people/${p.slug}/`) || feedL.includes(p.slug)) leaks++;
  if (p.name && p.name.length >= 3 && (strip.includes(p.name.toLowerCase()) || feedL.includes(p.name.toLowerCase()))) leaks++;
}
t(`real: no withheld person in the people strip or the feed (${leaks} found)`, leaks === 0);
t("real: the feed is well-formed enough to have its entries", /<entry>/.test(feed) && (feed.match(/<entry>/g) || []).length <= 50);

console.log(`  ${fails ? "FAIL" : "ok  "}  pulse-living  ${n - fails}/${n} checks (made-up fixture + the real people file: ${flagged} withheld, counts only)`);
process.exit(fails ? 1 : 0);
