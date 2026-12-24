import { type HeadingMismatch, type Point, type Points } from "@/api/skeleton";

export const DRAFT = "content/drafts/dt-overview/survey.md";
export const SYNC = "sample_dt_sync_2023";
export const LOOP = "A digital twin closes the loop.";

export const TEXT = `# Twins

## Before You Start

1. Say how old a reading is.

## How old

**Point:** A value has an age.
State moves [@${SYNC}].

**Not grounded:** Operators notice a stale dashboard.

**Unused pick:** \`${SYNC}\`, p. 1: ${LOOP}

**Point:** The budget is a decision.
A study says so [@${SYNC}].

A stray paragraph.

**Point:** A bare point.
`;

export function point(text: string, line: number, fields: Partial<Point> = {}): Point {
  return { kind: "point", text, support: "", citekeys: [], uncited: false, section: "How old", line, last: line, ...fields };
}

export const VALUE = point("A value has an age.", 9, { last: 10, support: `State moves [@${SYNC}].`, citekeys: [SYNC] });
export const CLAIM = point("Operators notice a stale dashboard.", 12, { kind: "not_grounded" });
export const PICK = point(`\`${SYNC}\`, p. 1: ${LOOP}`, 14, { kind: "unused_pick" });
export const BUDGET = point("The budget is a decision.", 16, { last: 17, support: `A study says so [@${SYNC}].`, citekeys: [SYNC] });
export const BARE = point("A bare point.", 21);
export const WAS = point("The network sets the budget.", 16, { last: 17 });

export const MISMATCH: HeadingMismatch = { outline: "The age", draft: "How old", line: 7, reason: "shared_points" };

export function points(fields: Partial<Points> = {}): Points {
  return {
    verb: "draft dossier points",
    command: "python -m chitragupta.draft dossier points x --json",
    version: "1",
    draft: DRAFT,
    genre: "textbook-chapter",
    stage: "skeleton",
    baseline: "001-skeleton",
    read_from: null,
    approved: null,
    entries: [VALUE, CLAIM, PICK, BUDGET, BARE],
    unparsed: [{ line: 19, text: "A stray paragraph." }],
    kept: [],
    moved: [{ was: VALUE, now: VALUE }],
    cut: [point("Dashboards show the delay.", 30)],
    new: [],
    uncertain: [{ id: "0a1b2c3d", was: WAS, now: BUDGET }],
    support_changed: [],
    unsupported: [{ entry: BARE, fault: "no_source", missing: [] }],
    objectives_unserved: [{ number: 1, text: "Say how old a reading is.", line: 5 }],
    prunable: [],
    heading_mismatches: [MISMATCH],
    unused_picks: [{ line: 14, citekey: SYNC, page: 1, words: LOOP, heading: "How old", digest: "0123456789ab" }],
    notes: [],
    ...fields,
  };
}

export const NOTHING_LEFT: Partial<Points> = {
  entries: [VALUE],
  unparsed: [],
  moved: [],
  cut: [],
  uncertain: [],
  unsupported: [],
  objectives_unserved: [],
  heading_mismatches: [],
  unused_picks: [],
};
