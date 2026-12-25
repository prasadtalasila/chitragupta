import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { tintOf } from "@/document/tint";
import { useAgentStore } from "@/stores/agent";
import { useConfirmStore } from "@/stores/confirm";
import DraftToolbar from "@/workspace/DraftToolbar.vue";
import { fitting } from "@/workspace/fit";
import { TOOL_NAMES } from "@/workspace/toolNames";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { FAILING, PASSING, binding, served } from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { GATE, stepsEntry } from "./steps-data";
import { sizeTools } from "./toolbar-dom";

describe("how many tools fit one row", () => {
  it("shows all with no menu, or the longest run that leaves room for it", () => {
    expect(fitting([100, 100, 100], 320, 40, 10, false)).toBe(3);
    expect(fitting([100, 100, 100], 319, 40, 10, false)).toBe(2);
    expect(fitting([100, 100, 100], 320, 40, 10, true)).toBe(2);
    expect(fitting([100, 100, 100], 60, 40, 10, false)).toBe(0);
    expect(fitting([], 0, 40, 10, false)).toBe(0);
  });
});

describe("the draft toolbar's one row", () => {
  let observer: ReturnType<typeof stubResizeObserver>;
  beforeEach(() => {
    observer = stubResizeObserver();
    withToken();
    served();
  });
  afterEach(() => {
    tintOf(PASSING).authors = [];
    unmountAll();
    vi.restoreAllMocks();
  });

  const DRAFTED: StepsEntry = { ...stepsEntry(), stage: "draft" };
  const said = (found: Element) => found.getAttribute("aria-label") ?? found.textContent!.replace(/[?○✓–].*$/, "").replace(/\s+/g, " ").trim();
  const row = () => [...document.querySelectorAll<HTMLElement>("[data-tool]")].map(said);
  const bar = () => document.querySelector<HTMLElement>('[role="toolbar"]')!;
  const menu = () => [...document.querySelectorAll<HTMLElement>("[data-more-item]")].map(said);

  async function shown(tools: number | null, props: Record<string, unknown> = {}, bound: string | null = null) {
    const size = sizeTools(tools);
    await mountWithApp(DraftToolbar, { draft: PASSING, mode: "read", fits: true, expect: "", entry: DRAFTED, carry: () => undefined, ...props });
    useAgentStore().$patch({ session: { ...SESSION, binding: bound ? binding(bound) : null } });
    await settle();
    return async (next: number | null) => {
      size(next);
      observer.resize(bar(), 1);
      await settle();
    };
  }

  async function openMenu(): Promise<void> {
    document.querySelector<HTMLElement>("[data-more]")!.click();
    await settle();
  }

  it("runs in the order of use", async () => {
    await shown(null);
    expect(row()).toEqual(["⫼ Side by side", "Read", "Edit", "Revise…", "Hand to agent", "Check citations", "Stamp", "Contributors", "Carry…"]);
  });

  it("moves what does not fit into the menu, from the right, and back when there is room again", async () => {
    const resize = await shown(2);
    expect(row()).toEqual(["⫼ Side by side", "Read", "Edit", "Revise…", "Hand to agent", "More actions"]);
    await openMenu();
    expect(menu()).toEqual(["Check citations", "Stamp", "Contributors", "Carry…"]);
    await openMenu();
    await resize(6);
    expect(row()).toHaveLength(9);
    expect(row()).not.toContain("More actions");
  });

  it("puts Side by side first in the menu, greyed, where two halves do not fit", async () => {
    await shown(6, { fits: false });
    expect(row().slice(0, 2)).toEqual(["Read", "Edit"]);
    expect(bar().textContent).not.toContain("Needs more width");
    await openMenu();
    expect(menu()[0]).toBe("⫼ Side by side");
    const split = document.querySelector<HTMLButtonElement>('[data-more-item="split"]')!;
    expect(split.disabled).toBe(true);
    expect(document.getElementById(split.getAttribute("aria-describedby")!)?.textContent).toBe("Needs more width");
  });

  it("names each renamed tool's command in its tooltip, in the row and in the menu", async () => {
    const resize = await shown(null);
    for (const [at, tool] of [["[data-gate]", "gate"], ["[data-stamp]", "stamp"], ["[data-tint]", "tint"]] as const) expect(document.querySelector(at)!.getAttribute("title")).toContain(TOOL_NAMES[tool].command);
    await resize(0);
    await openMenu();
    for (const tool of ["gate", "stamp", "tint"] as const) expect(document.querySelector(`[data-more-item="${tool}"]`)!.getAttribute("title")).toContain(TOOL_NAMES[tool].command);
  });

  it("calls the tint Contributors whoever wrote the draft", async () => {
    tintOf(PASSING).authors = ["agents", "Ada"];
    await shown(null);
    expect(row()).toContain("Contributors");
  });

  it("gives focus to the menu when the tool that holds it moves there, and keeps one tool in the tab order", async () => {
    const resize = await shown(null);
    document.querySelector<HTMLElement>("[data-stamp]")!.focus();
    await resize(1);
    expect(document.activeElement).toBe(document.querySelector("[data-more]"));
    expect([...document.querySelectorAll<HTMLElement>("[data-tool]")].filter((tool) => tool.tabIndex === 0)).toEqual([document.activeElement]);
  });

  it("leaves focus alone when a resize moves another tool", async () => {
    const resize = await shown(null);
    document.querySelector<HTMLElement>("[data-revise]")!.focus();
    await resize(2);
    expect(document.activeElement).toBe(document.querySelector("[data-revise]"));
  });

  it("measures a tool that arrives later before it decides", async () => {
    await shown(5, { entry: null }, FAILING);
    expect(row()).not.toContain("More actions");
    useAgentStore().$patch({ session: { ...SESSION, binding: binding(PASSING) } });
    await settle();
    expect(row()).toContain("Agent writes");
  });

  it("keeps focus on the menu while a tool with new words is measured", async () => {
    const entry = ref<StepsEntry | null>(null);
    sizeTools(1);
    await mountWithApp({ setup: () => () => h(DraftToolbar, { draft: PASSING, mode: "read", fits: true, expect: "", entry: entry.value }) });
    await settle();
    document.querySelector<HTMLElement>("[data-more]")!.focus();
    entry.value = stepsEntry();
    await settle();
    expect(document.querySelector("[data-gate]")).toBeNull();
    expect(document.activeElement).toBe(document.querySelector("[data-more]"));
  });

  it("gives the menu's focus to the last tool once everything fits", async () => {
    const resize = await shown(1);
    document.querySelector<HTMLElement>("[data-more]")!.focus();
    await resize(6);
    expect(document.activeElement).toBe(document.querySelector("[data-carry]"));
  });

  it("sets the agent's own actions apart from the tools after them in the menu", async () => {
    await shown(0, {}, PASSING);
    await openMenu();
    const kids = [...document.querySelector('[data-slot="popover-content"]')!.children].map((found) => found.getAttribute("data-more-item") ?? found.tagName);
    expect(kids.slice(0, 6)).toEqual(["revise", "P", "take-back", "roll-back", "HR", "gate"]);
  });

  it("never opens a form by itself when its tool comes back to the row", async () => {
    const resize = await shown(null);
    document.querySelector<HTMLElement>("[data-revise]")!.click();
    await settle();
    expect(document.querySelector('[data-slot="popover-content"]')).not.toBeNull();
    await resize(0);
    await resize(6);
    expect(document.querySelector("[data-revise]")).not.toBeNull();
    expect(document.querySelector('[data-slot="popover-content"]')).toBeNull();
  });

  it("asks before stamping from the menu", async () => {
    await shown(0);
    await openMenu();
    document.querySelector<HTMLElement>('[data-more-item="stamp"]')!.click();
    await settle();
    await settle();
    expect(useConfirmStore().pending?.route).toBe("/api/draft/dossier/stamp");
  });

  it("checks the citations from the menu", async () => {
    served({ [`/api/draft/gate?draft=${encodeURIComponent(PASSING)}`]: [{ status: 200, body: GATE }] });
    const changed = vi.fn();
    await shown(0, { onChanged: changed });
    await openMenu();
    document.querySelector<HTMLElement>('[data-more-item="gate"]')!.click();
    await settle();
    await settle();
    expect(changed).toHaveBeenCalledOnce();
  });
});
