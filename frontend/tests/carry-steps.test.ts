import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import DraftToolbar from "@/workspace/DraftToolbar.vue";

import { settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { listed } from "./carry-data";
import { PASSING } from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { menu, stepButton, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});
afterEach(unmountAll);

describe("the Carries step", () => {
  it("is an advanced step of the Draft group that lists the draft's carries", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { carries: { draft: DRAFT, carries: [listed({ target: DRAFT })], unfinished: [] } }, "?step=carries");
    expect(menu().find((group) => group.startsWith("Draft"))).toBe("Draft: –Skeleton, not used: ○Content, pending: References: Render: Carries");
    expect(document.querySelector('[data-pane="step"] [data-screen-heading]')?.textContent).toBe("Carries · Twins at a glance");
    await vi.waitFor(() => expect(document.querySelector("[data-carry-row]")).not.toBeNull());
    expect(fetcher.mock.calls.some(([path]) => path === `/api/draft/carry/list?${new URLSearchParams({ draft: DRAFT })}`)).toBe(true);
    expect(stepButton("carries")).not.toBeNull();
  });

  it("reads the steps again after an Undo there", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { carries: { draft: DRAFT, carries: [listed({ target: DRAFT })], unfinished: [] } }, "?step=carries");
    await vi.waitFor(() => expect(document.querySelector("[data-row-undo]")).not.toBeNull());
    const before = fetcher.mock.calls.filter(([path]) => String(path).includes("steps=true")).length;
    fetcher.mockImplementationOnce(() => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ carry: "20261214-101500-ab12", kind: "copy", source: DRAFT, target: DRAFT, restored: [], deleted: [], snapshots: [], warnings: [], notes: [], overwritten: [], unplaced: [], command: "webapp: undo carry", agent_bound: false }) }) as never);
    document.querySelector<HTMLButtonElement>("[data-row-undo]")!.click();
    await vi.waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path).includes("steps=true")).length).toBeGreaterThan(before));
  });
});

describe("the toolbar's Carry…", () => {
  beforeEach(() => {
    stubResizeObserver();
    withToken();
  });

  it("joins the toolbar's arrow-key order and starts a carry, unless the draft has unsaved changes", async () => {
    const carry = vi.fn();
    await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: true, entry: null, carry, carryBlocked: null });
    await settle();
    const button = document.querySelector<HTMLButtonElement>("[data-carry]")!;
    expect([button.hasAttribute("data-tool"), button.textContent!.trim()]).toEqual([true, "Carry…"]);
    button.click();
    expect(carry).toHaveBeenCalledTimes(1);
    unmountAll();
    await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: true, entry: null, carry, carryBlocked: "Save first: the editor has unsaved changes." });
    await settle();
    const blocked = document.querySelector<HTMLButtonElement>("[data-carry]")!;
    expect(blocked.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(blocked.getAttribute("aria-describedby")!)!.textContent).toBe("Save first: the editor has unsaved changes.");
    blocked.click();
    expect(carry).toHaveBeenCalledTimes(1);
  });
});
