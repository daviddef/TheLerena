/* What is new here, and the archive in numbers: the kit computes it at build time from this archive's own logs (kit/docs/whats-new.md).
   This file is the only Lerena-specific part: which JSON is which, and the one count no log holds. */
import { buildPulse } from "@daviddef/archive-kit/lib/pulse.js";
import { loadReceipts } from "@daviddef/archive-kit/lib/receipts.js";
import searched from "../data/searched.json";
import corrections from "../data/corrections.json";
import worklist from "../data/worklist.json";
import people from "../data/people.json";
import snapshots from "../data/snapshots.json";
import { cutoffYear } from "@daviddef/archive-kit/lib/person.js";
import { livingGuardOf } from "./living-guard.js";

export const pulse = buildPulse({
  searched, corrections, worklist,
  counts: { people: people.length },
  /* the people this archive withholds (people.json living / noindex) never show in the people strip, the chips or the feed;
     the line is the kit's own living year (this year minus 80). Tested in tools/pulse-living-test.mjs. */
  living: livingGuardOf(people, cutoffYear()),
  /* the archive's own published, cropped snapshots (data/snapshots.json): a research row for one shows its thumbnail */
  snapshots: snapshots.rows,
  /* the Atlas's receipt for each search row (null on any failure: a build never fails because the Atlas is unreachable).
     searched.json is passed UNMAPPED, so a row's key on the page is the key the Atlas importer wrote. */
  receipts: await loadReceipts("lerena"),
});
