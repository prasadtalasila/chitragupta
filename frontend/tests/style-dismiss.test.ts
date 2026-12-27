import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { buffers } from "@/editor/buffers";
import { useShellStore } from "@/stores/shell";

import { held } from "./checks-dom";
import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { reasonOf } from "./reasons-dom";
import { style } from "./style-cards-data";
import { DRAFT } from "./steps-data";
import { all, button, checked, find, finding, press, shown, styleAt, type, words } from "./style-page-dom";

const DISMISS = "/api/draft/style/dismiss";
const RESTORE = "/api/draft/style/restore";
const WAIT = "Wait for the running action to finish.";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  unmountAll();
  buffers.clear();
});

const report = (fields: Record<string, unknown>, findings?: object[]) => {
  const found = style(findings);
  Object.assign(found.drafts[0]!, fields);
  return found;
};
const live = () => all("[data-style-findings] [data-style-finding]").map((row) => row.dataset.styleFinding);
const dismissed = () => all("[data-style-dismissed] [data-style-finding]").map((row) => row.dataset.styleFinding);

describe("dismissing a style finding on the page", () => {
  it("dismisses with a reason, and restores from the closed Dismissed part", async () => {
    const { bodies } = await styleAt(observer);
    await checked();
    expect([find<HTMLDetailsElement>("[data-style-dismissed]").open, dismissed()]).toEqual([false, ["z.0001", "p.0001"]]);
    expect(words(find("[data-style-dismissed] summary"))).toBe("Dismissed (2)");
    await press(button("Dismiss…", finding("s.0001")));
    const box = finding("s.0001").querySelector("input")!;
    expect(document.activeElement).toBe(box);
    expect(words(finding("s.0001"))).toContain("kept in dossier; returns if this sentence changes");
    await type(box, " house spelling ");
    await press(button("Dismiss", finding("s.0001")));
    expect(bodies(DISMISS)[0]).toMatchObject({ draft: DRAFT, id: "s.0001", reason: "house spelling" });
    expect(live()).toEqual(["d.0001", "c.0001", "w.0001"]);
    expect(dismissed()).toEqual(["z.0001", "p.0001", "s.0001"]);
    expect(words(finding("s.0001"))).toContain("dismissed 2026-12-26: house spelling");
    expect(document.activeElement).not.toBe(document.body);
    await press(button("Restore", finding("s.0001")));
    expect(bodies(RESTORE)[0]).toMatchObject({ draft: DRAFT, id: "s.0001" });
    expect(live()).toContain("s.0001");
    expect(document.activeElement).not.toBe(document.body);
    expect(useShellStore().said).toBe("Done: Restore");
    expectFolded();
  });

  it("closes the reason box again, and shows a refused dismissal at its finding", async () => {
    await styleAt(observer, { refused: { [DISMISS]: { status: 400, reason: "usage", message: "It has no dossier." } } });
    await checked();
    await press(button("Dismiss…", finding("s.0001")));
    await press(button("Cancel", finding("s.0001")));
    expect(finding("s.0001").querySelector("input")).toBeNull();
    expect(document.activeElement).toBe(button("Dismiss…", finding("s.0001")));
    await press(button("Dismiss…", finding("s.0001")));
    await press(button("Dismiss", finding("s.0001")));
    expect(words(finding("s.0001").querySelector("[role=alert]"))).toBe("It has no dossier.");
  });

  it("says at each button that waits why it does", async () => {
    const { fetcher } = await styleAt(observer);
    await checked();
    const release = held(fetcher as never, DISMISS);
    await press(button("Dismiss…", finding("s.0001")));
    await press(button("Dismiss", finding("s.0001")));
    const off = all("[data-style-page] button:disabled");
    expect(off.length).toBeGreaterThan(4);
    expect(new Set(off.map(reasonOf))).toEqual(new Set([WAIT]));
    release();
    await shown();
    expect(all("[data-style-page] button:disabled")).toEqual([]);
  });

  it("lists dismissals whose sentence is gone, for a finding about the whole draft offers no place", async () => {
    const lapsed = [{ id: "l.1", rule: "A.B", match: "x", sentence: "An old sentence.", reason: "fine", date: "2026-12-01", by: "person" }];
    await styleAt(observer, { style: report({ lapsed }) });
    await checked();
    expect(words(finding("l.1"))).toBe("An old sentence. no longer in the draft · dismissed 2026-12-01: fine Restore");
    expect(finding("z.0001").querySelector("a")).toBeNull();
    expect(words(finding("z.0001"))).toContain("whole draft");
    await press(button("Restore", finding("l.1")));
    expect(finding("l.1")).toBeNull();
    expect(words(find("[data-style-dismissed] summary"))).toBe("Dismissed (2)");
  });

  it("shows a refused restore at its row", async () => {
    const lapsed = [{ id: "l.1", rule: "A.B", match: "x", sentence: "An old sentence.", reason: null, date: "2026-12-01", by: "person" }];
    await styleAt(observer, { style: report({ lapsed }), refused: { [RESTORE]: { status: 400, reason: "usage", message: "It is not dismissed." } } });
    await checked();
    for (const id of ["p.0001", "l.1"]) {
      await press(button("Restore", finding(id)));
      expect(words(finding(id).querySelector("[role=alert]"))).toBe("It is not dismissed.");
    }
  });
});
