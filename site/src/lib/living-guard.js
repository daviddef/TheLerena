/* Who What's new must never show: the people this archive's own person pages withhold (28 December 2026, What's new v3).
   The rule is the archive's, read from the people file at build time, never typed here: tools/build-people.py marks a person `living`
   (a page of name and relationships only) or `noindex` (held out of publication), and src/lib/families.js `listable()` counts neither.
   buildPulse({ living }) keeps both out of the people strip, the was / now chips, each row's "found for" list and the feed.
   Pure (no JSON import, no network) so tools/pulse-living-test.mjs can run it in node with a made-up fixture. */
export const withheld = (p) => !!p && !!p.slug && (p.living === true || !!p.noindex);

export function livingGuardOf(people, cutoffYear) {
  const held = (Array.isArray(people) ? people : []).filter(withheld);
  return {
    paths: held.map((p) => `/people/${p.slug}/`),
    slugs: held.map((p) => p.slug),
    names: held.map((p) => p.name).filter((n) => typeof n === "string" && n.trim()),
    cutoffYear,
  };
}
