import { describe, expect, it } from "vitest";

import { action, ACTIONS, actionsAt, unavailable } from "@/actions/actions";
import { gateLines, outlineLines, synthesisLines } from "@/actions/lines";
import type { DossierOutlinePayload } from "@/api/generated/draft/dossier/outline";
import type { GatePayload } from "@/api/generated/draft/gate";
import type { SynthesisPayload } from "@/api/generated/review/synthesis";
import { foldedWidth, ICON, STRIP } from "@/layout/sizes";
import { fit, HANDLE, yieldsAt } from "@/layout/tiers";
import { STAGE_MARKS, stageName, TASK_MARKS } from "@/steps/marks";

import { DRAFT, GATE, KEY, OUTLINE, stepsEntry, SYNTHESIS } from "./steps-data";

describe("the yield rule", () => {
  it.each([
    ["wide", 1440, false],
    ["medium", 1024, true],
    ["narrow", 820, false],
  ] as const)("lays a yielding rail out in the %s tier at %ipx", (tier, width, expected) => {
    expect(yieldsAt(tier, width, 280 + 380 + 2 * HANDLE)).toBe(expected);
  });

  it("puts the rail in its icon form before the Outline step needs anything shrunk", () => {
    const taken = 280 + 380 + 2 * HANDLE + 260;
    expect(yieldsAt("wide", 1200, taken)).toBe(true);
    expect(yieldsAt("wide", 1280, taken)).toBe(true);
    expect(yieldsAt("wide", 1440, taken)).toBe(false);
    expect(yieldsAt("wide", 1200, 280 + 700 + 2 * HANDLE)).toBe(true);
    expect(fit(1100, ICON + 260, 280)).toBe("medium");
  });

  it("takes the tier from the minimums, the rail's being its icon form", () => {
    expect(fit(1200, ICON + 260, 280)).toBe("wide");
    expect(fit(1440, 260, 380)).toBe("wide");
    expect(fit(1200, 280, 700)).toBe("medium");
  });

  it("folds the rail and the subway to their icon form, every other pane to the strip", () => {
    expect([foldedWidth("rail"), foldedWidth("subway"), foldedWidth("corpus")]).toEqual([ICON, ICON, STRIP]);
  });
});

describe("marks", () => {
  it("says every state in words beside an icon", () => {
    for (const mark of [...Object.values(TASK_MARKS), ...Object.values(STAGE_MARKS)]) {
      expect(mark.icon).not.toBe("");
      expect(mark.words).toMatch(/^[a-z ]+$/);
    }
    expect(TASK_MARKS.unrecorded.words).toBe("not recorded by any file");
  });

  it("names a stage with its number, label and state", () => {
    expect(stageName(stepsEntry().stages[3]!, 3)).toBe("4. Draft, current");
  });
});

describe("actions", () => {
  it("holds every read and write the screens draw, each write unavailable until it is ready", () => {
    expect(ACTIONS.filter((found) => found.kind === "write").map((found) => found.label)).toEqual([
      "Snapshot",
      "Outline from draft",
      "Edit",
      "Render",
      "Redline",
      "Evidence",
      "References",
      "Rerun agenda",
      "Recheck agenda",
      "Accept finding",
      "Sign the outline",
      "Accept chapter",
      "Assemble",
      "Sync",
    ]);
    expect(ACTIONS.filter(unavailable).every((found) => found.kind === "write")).toBe(true);
    expect(unavailable(action("status"))).toBe(false);
    expect(unavailable({ ...action("snapshot"), ready: true })).toBe(false);
    expect(ACTIONS.filter((found) => found.kind === "write" && found.ready).map((found) => found.id)).toEqual(["snapshot", "outline-from-draft", "edit", "render", "redline", "evidence", "references", "rerun-agenda", "recheck-agenda", "accept-finding", "sign-outline", "accept-chapter", "sync"]);
  });

  it("draws each stage's and stop's own actions", () => {
    expect(actionsAt("check").map((found) => found.id)).toEqual(["status", "gate", "show-agenda", "synthesis", "snapshot", "rerun-agenda", "recheck-agenda"]);
    expect(actionsAt("output").map((found) => found.id)).toEqual(["status", "snapshot", "render", "redline", "evidence", "references"]);
    expect(actionsAt("signoff_1").map((found) => found.id)).toEqual(["status", "spec-status", "show-outline", "sign-outline"]);
  });
});

describe("lines", () => {
  it("says a gate's verdict and each key it fails on", () => {
    expect(gateLines(GATE as GatePayload)).toEqual([`${DRAFT}: OK, 4 citations.`]);
    const failing = { ...GATE, problem: "No ledger.", files: [{ ...GATE.files[0]!, ok: false, unknown: [{ line: 3, citekey: KEY, status: "no_pdf" }, { line: 4, citekey: KEY, status: null }] }] };
    expect(gateLines(failing as GatePayload)).toEqual(["No ledger.", `${DRAFT}: FAIL.`, `Line 3: ${KEY} (no_pdf)`, `Line 4: ${KEY}`]);
  });

  it("says an outline's problems, or that it passes", () => {
    expect(outlineLines(OUTLINE as DossierOutlinePayload)).toEqual(["One: no queries"]);
    expect(outlineLines({ ...OUTLINE, problems: [] } as DossierOutlinePayload)).toEqual(["content/dossiers/x/outline.md: OK, 0 sections."]);
  });

  it("says a synthesis's counts and findings", () => {
    expect(synthesisLines(SYNTHESIS as SynthesisPayload)).toEqual([
      "5 units (paragraph): 1 uncited, 2 on one source, 2 on several.",
      "Line 7: single_key_run",
    ]);
  });
});
