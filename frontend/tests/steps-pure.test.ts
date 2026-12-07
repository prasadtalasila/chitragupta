import { describe, expect, it } from "vitest";

import { action, ACTIONS, actionsAt, unavailable } from "@/actions/actions";
import { gateLines } from "@/actions/lines";
import type { GatePayload } from "@/api/generated/draft/gate";
import { foldedWidth, ICON, STRIP } from "@/layout/sizes";
import { fit, HANDLE, yieldsAt } from "@/layout/tiers";
import { STAGE_MARKS, TASK_MARKS } from "@/steps/marks";

import { DRAFT, GATE, KEY } from "./steps-data";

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
    expect([foldedWidth("rail"), foldedWidth("subway"), foldedWidth("list")]).toEqual([ICON, ICON, STRIP]);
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
});

describe("actions", () => {
  it("holds every read and write the Book screen and the status bar draw, each write unavailable until it is ready", () => {
    expect(ACTIONS.filter((found) => found.kind === "write").map((found) => found.label)).toEqual(["Accept finding", "Sign the outline", "Accept chapter", "Assemble", "Sync"]);
    expect(ACTIONS.filter(unavailable).map((found) => found.id)).toEqual(["assemble"]);
    expect(unavailable(action("status"))).toBe(false);
    expect(unavailable({ ...action("assemble"), ready: true })).toBe(false);
  });

  it("draws each stop's own actions", () => {
    expect(actionsAt("chapter").map((found) => found.id)).toEqual(["status", "gate", "show-agenda", "accept-chapter"]);
    expect(actionsAt("signoff_1").map((found) => found.id)).toEqual(["status", "spec-status", "show-outline", "sign-outline"]);
  });
});

describe("lines", () => {
  it("says a gate's verdict and each key it fails on", () => {
    expect(gateLines(GATE as GatePayload)).toEqual([`${DRAFT}: OK, 4 citations.`]);
    const failing = { ...GATE, problem: "No ledger.", files: [{ ...GATE.files[0]!, ok: false, unknown: [{ line: 3, citekey: KEY, status: "no_pdf" }, { line: 4, citekey: KEY, status: null }] }] };
    expect(gateLines(failing as GatePayload)).toEqual(["No ledger.", `${DRAFT}: FAIL.`, `Line 3: ${KEY} (no_pdf)`, `Line 4: ${KEY}`]);
  });
});
