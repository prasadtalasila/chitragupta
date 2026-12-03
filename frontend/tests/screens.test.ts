import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, pointerDrag, stubResizeObserver, unmountAll } from "./helpers";

const OVERVIEW = "sample_dt_overview_2024";

function shellRoot(): HTMLElement {
  return document.querySelector("body [data-tier]") as HTMLElement;
}

function pane(name: string): HTMLElement {
  return document.querySelector(`[data-pane="${name}"]`) as HTMLElement;
}

function handles(): string[] {
  return [...document.querySelectorAll('[role="separator"]')].map((found) => found.getAttribute("aria-label") as string);
}

function tabs(): string[] {
  return [...document.querySelectorAll('[aria-label="Screens"] [role="tab"]')].map((found) => found.textContent?.trim() as string);
}

function tab(name: string): HTMLElement {
  return [...document.querySelectorAll<HTMLElement>('[aria-label="Screens"] [role="tab"]')].find((found) => found.textContent?.trim().startsWith(name)) as HTMLElement;
}

function key(init: KeyboardEventInit, target: EventTarget = document.body): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
});

afterEach(unmountAll);

async function shellAt(width: number, at = "/") {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(shellRoot(), width);
  for (const group of document.querySelectorAll("[data-panel-group-id]:not([data-panel])")) observer.resize(group, width);
  await settle();
  return mounted;
}

async function visit(router: Awaited<ReturnType<typeof shellAt>>["router"], path: string) {
  await router.push(path);
  for (const group of document.querySelectorAll("[data-panel-group-id]:not([data-panel])")) observer.resize(group, 1440);
  await settle();
}

describe("the screens", () => {
  it("moves one Agent pane between every screen and tier without remounting it", async () => {
    const { router } = await shellAt(1440);
    const agent = pane("agent");
    for (const path of ["/corpus", `/paper/${OVERVIEW}`, "/workspace", "/"]) {
      for (const width of [1440, 1024, 375]) {
        await visit(router, path);
        observer.resize(shellRoot(), width);
        await settle();
        expect(document.querySelectorAll('[data-pane="agent"]')).toHaveLength(1);
        expect(pane("agent")).toBe(agent);
        const screen = useLayoutStore().screen;
        expect(document.getElementById(`host-${screen}-${useLayoutStore().tier}-agent`)?.contains(agent)).toBe(true);
      }
      observer.resize(shellRoot(), 1440);
      await settle();
    }
  });

  it.each([
    ["/", ["Resize Agent pane"], "Home"],
    ["/corpus", ["Resize details", "Resize Agent pane"], "Corpus"],
    [`/paper/${OVERVIEW}`, ["Resize results list", "Resize Agent pane"], "Paper"],
  ])("names the handles of %s at 1440px and gives it a heading", async (path, named, heading) => {
    await shellAt(1440, path);
    expect(handles()).toEqual(named);
    expect(document.querySelector("[data-screen-heading]")?.textContent).toBe(heading);
  });

  it.each(["/", "/corpus", `/paper/${OVERVIEW}`])("keeps one handle at 1024px on %s, and the third pane in a sheet", async (path) => {
    await shellAt(1024, path);
    expect(handles()).toEqual(["Resize Agent pane"]);
    expect(pane("detail") ?? pane("list")).toBeNull();
  });

  it("opens the side pane's sheet from Ctrl+Shift+1 or 2 on a medium screen", async () => {
    await shellAt(1024, "/corpus");
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    expect(document.activeElement).toBe(pane("detail"));
  });

  it.each([
    ["/corpus", "Resize details", "detail", 320],
    [`/paper/${OVERVIEW}`, "Resize results list", "list", 260],
    ["/", "Resize Agent pane", "agent", 380],
  ] as const)("puts %s's pane back to its default width on a double-click of %s", async (path, name, side, px) => {
    localStorage.setItem(side === "agent" ? "chitragupta.layout.agent" : `chitragupta.layout.${side === "list" ? "reader" : "explorer"}.${side}`, "300");
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1440, height: 800 } as DOMRect);
    await shellAt(1440, path);
    document.querySelector(`[aria-label="${name}"]`)?.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await settle();
    expect(useLayoutStore().widths[side]).toBe(px);
  });

  it("holds every panel but a focused handle's neighbours at its width, and lets go on blur", async () => {
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 300.6, height: 800 } as DOMRect);
    await shellAt(1440, "/corpus");
    const layout = useLayoutStore();
    const agentHandle = document.querySelector('[aria-label="Resize Agent pane"]') as HTMLElement;
    agentHandle.dispatchEvent(new FocusEvent("focus"));
    expect(layout.pins).toEqual({ table: 299 });
    expect(layout.flexMin("table")).toBeCloseTo((299 / 1438) * 100);
    document.body.dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
    expect(layout.pins).toEqual({});
    agentHandle.dispatchEvent(new FocusEvent("focus"));
    agentHandle.dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
    layout.setWidth(1440);
    expect(layout.pins).toEqual({ table: 299 });
    layout.setWidth(1300);
    expect(layout.pins).toEqual({});
    const detailHandle = document.querySelector('[aria-label="Resize details"]') as HTMLElement;
    detailHandle.dispatchEvent(new PointerEvent("pointerdown"));
    detailHandle.dispatchEvent(new FocusEvent("focus"));
    expect(layout.pins).toEqual({});
    window.dispatchEvent(new PointerEvent("pointerup"));
    detailHandle.dispatchEvent(new FocusEvent("focus"));
    expect(layout.pins).toEqual({ agent: 299 });
  });

  it("holds no collapsed panel", async () => {
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 40, height: 800 } as DOMRect);
    await shellAt(1440, "/corpus");
    document.querySelector('[aria-label="Resize Agent pane"]')?.dispatchEvent(new FocusEvent("focus"));
    expect(useLayoutStore().pins).toEqual({});
  });

  it("restores the far panel after a pointer drag on reader and explorer", async () => {
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1440, height: 800 } as DOMRect);
    const { router } = await shellAt(1440, `/paper/${OVERVIEW}`);
    const layout = useLayoutStore();
    await pointerDrag("Resize results list", "agent", 380, 40, () => layout.resize("list", 1018));
    expect(layout.widths).toMatchObject({ agent: 380, list: 678 });
    document.querySelector('[aria-label="Resize results list"]')?.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await settle();
    await pointerDrag("Resize Agent pane", "list", 260, 40, () => layout.resize("agent", 500));
    expect(layout.widths.list).toBe(260);
    await visit(router, "/corpus");
    await pointerDrag("Resize Agent pane", "table", 738, 420, () => layout.resize("agent", 978));
    expect(layout.widths.agent).toBeLessThan(978);
  });

  it("holds the results list in a left sheet on a medium screen", async () => {
    await shellAt(1024, `/paper/${OVERVIEW}`);
    useShellStore().corpusDrawerOpen = true;
    await settle();
    const sheet = document.querySelector('[role="dialog"]') as HTMLElement;
    expect(sheet.querySelector('[data-pane="list"]')).not.toBeNull();
    expect(sheet.textContent).toContain("Results");
    [...sheet.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === "Close")?.click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(false);
  });

  it("focuses the table, the details and the Agent with Ctrl+Shift+1/2/3 on the explorer", async () => {
    await shellAt(1440, "/corpus");
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(document.activeElement).toBe(pane("table"));
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(document.activeElement).toBe(pane("detail"));
  });

  it("expands a collapsed details pane it is asked to focus", async () => {
    localStorage.setItem("chitragupta.layout.explorer.detail.collapsed", "true");
    await shellAt(1440, "/corpus");
    expect(document.querySelector('[aria-label="Show the details"]')).not.toBeNull();
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(useLayoutStore().collapsed.detail).toBe(false);
  });

  it("says politely that the landing has no middle pane", async () => {
    await shellAt(1440);
    const before = document.activeElement;
    expect(key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true }).defaultPrevented).toBe(true);
    await settle();
    expect(document.activeElement).toBe(before);
    expect(document.querySelector("[data-ask-said]")?.textContent).toBe("This screen has two panes, so there is no middle pane to focus.");
  });

  it("focuses a new screen's heading after a route change, but not on the first load", async () => {
    const { router } = await shellAt(1440);
    expect(document.activeElement).toBe(document.body);
    await visit(router, "/corpus");
    expect(document.activeElement).toBe(document.querySelector("[data-screen-heading]"));
    expect(document.activeElement?.textContent).toBe("Corpus");
    pane("table").focus();
    await visit(router, "/corpus?q=twin");
    expect(document.activeElement).toBe(pane("table"));
  });

  it("records the explorer's last URL", async () => {
    const { router } = await shellAt(1440);
    await visit(router, "/corpus?q=twin");
    expect(useShellStore().explorerPath).toBe("/corpus?q=twin");
  });

  it("sends an unknown route to the landing", async () => {
    const { router } = await shellAt(1440, "/nowhere");
    expect(router.currentRoute.value.name).toBe("landing");
  });
});

describe("the tabs below 900px", () => {
  it("shows Home, Corpus and Agent on the landing, the Agent last", async () => {
    await shellAt(375);
    expect(tabs()).toEqual(["Home", "Corpus", "Agent"]);
    expect(tab("Home").getAttribute("aria-selected")).toBe("true");
  });

  it("goes to the Agent and back through the route, and to the other screen by a link", async () => {
    const { router } = await shellAt(375);
    useShellStore().explorerPath = "/corpus?q=twin";
    tab("Agent").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("agent");
    expect(tab("Agent").getAttribute("aria-selected")).toBe("true");
    tab("Home").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.fullPath).toBe("/");
    tab("Corpus").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.fullPath).toBe("/corpus?q=twin");
    expect(tab("Corpus").getAttribute("aria-selected")).toBe("true");
    tab("Home").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.name).toBe("landing");
  });

  it("shows the Agent tab for Ctrl+Shift+3, and the main tab for Ctrl+Shift+1", async () => {
    const { router } = await shellAt(375, "/corpus");
    key({ code: "Digit3", key: "#", ctrlKey: true, shiftKey: true });
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("agent");
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(router.currentRoute.value.query.pane).toBeUndefined();
    expect(document.activeElement).toBe(pane("table"));
  });

  it("marks the Agent tab while the agent waits", async () => {
    await shellAt(375, "/corpus");
    const { useAgentStore } = await import("@/stores/agent");
    useAgentStore().$patch({ pending: [{ seq: 1 } as never] });
    await settle();
    expect(document.querySelector("[data-waiting-dot]")).not.toBeNull();
  });
});
