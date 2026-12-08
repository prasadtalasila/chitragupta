import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { ResizableHandle, ResizablePanel } from "@/components/ui/resizable";
import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, OUTLINE, stubResizeObserver, unmountAll } from "./helpers";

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
  await settle();
  return mounted;
}

async function visit(router: Awaited<ReturnType<typeof shellAt>>["router"], path: string) {
  await router.push(path);
  await settle();
}

describe("the screens", () => {
  it("moves one Agent pane between every screen and tier without remounting it", async () => {
    const { router } = await shellAt(1440);
    const agent = pane("agent");
    for (const path of ["/corpus", `/paper/${OVERVIEW}`, OUTLINE, "/"]) {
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
    ["/", ["Resize the console", "Resize Agent pane"], "Home"],
    ["/corpus", ["Resize the corpus menu", "Resize the console", "Resize Agent pane"], "Search"],
    [`/paper/${OVERVIEW}`, ["Resize results list", "Resize the console", "Resize Agent pane"], "Paper"],
  ])("names the handles of %s at 1440px and gives it a heading", async (path, named, heading) => {
    await shellAt(1440, path);
    expect(handles()).toEqual(named);
    expect(document.querySelector("[data-screen-heading]")?.textContent).toBe(heading);
  });

  it.each(["/", "/corpus", `/paper/${OVERVIEW}`])("keeps one handle at 1024px on %s, and the third pane in a sheet", async (path) => {
    await shellAt(1024, path);
    expect(handles()).toEqual(["Resize the console", "Resize Agent pane"]);
    expect(pane("menu") ?? pane("list")).toBeNull();
  });

  it("opens the side pane's sheet from Ctrl+Shift+1 or 2 on a medium screen", async () => {
    await shellAt(1024, "/corpus");
    expect(document.querySelector('[aria-label="Corpus, icons"]')).not.toBeNull();
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    expect(document.activeElement).toBe(pane("menu"));
  });

  it.each([
    ["/corpus", "Resize the corpus menu", "menu", 240],
    [`/paper/${OVERVIEW}`, "Resize results list", "list", 260],
    ["/", "Resize Agent pane", "agent", 380],
  ] as const)("puts %s's pane back to its default width on a double-click of %s", async (path, name, side, px) => {
    localStorage.setItem(side === "agent" ? "chitragupta.layout.agent" : `chitragupta.layout.${side === "list" ? "reader" : "corpus"}.${side}`, "300");
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1440, height: 800 } as DOMRect);
    await shellAt(1440, path);
    for (const group of document.querySelectorAll("[data-panel-group-id]:not([data-panel])")) observer.resize(group, 1440);
    await settle();
    document.querySelector(`[aria-label="${name}"]`)?.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await settle();
    expect(useLayoutStore().widths[side]).toBe(px);
  });

  it("saves a side pane's width only from its own handle, never while the Agent's moves", async () => {
    const { wrapper } = await shellAt(1440, "/corpus");
    const layout = useLayoutStore();
    const menu = wrapper.findAllComponents(ResizablePanel).find((found) => found.props("id") === "menu")!;
    const agentHandle = document.querySelector('[aria-label="Resize Agent pane"]') as HTMLElement;
    agentHandle.dispatchEvent(new PointerEvent("pointerdown"));
    expect(layout.handling).toBe("agent");
    menu.vm.$emit("resize", 250);
    expect(layout.widths.menu).toBe(240);
    window.dispatchEvent(new PointerEvent("pointerup"));
    expect(layout.handling).toBeNull();
    const menuHandle = document.querySelector('[aria-label="Resize the corpus menu"]') as HTMLElement;
    menuHandle.dispatchEvent(new PointerEvent("pointerdown"));
    expect(layout.handling).toBe("menu");
    menu.vm.$emit("resize", 250);
    expect(layout.widths.menu).toBe(250);
    window.dispatchEvent(new PointerEvent("pointercancel"));
    expect(layout.handling).toBeNull();
  });

  it("holds the side pane's form while a pointer drags a handle, and lets go when the drag or the window changes", async () => {
    const { wrapper } = await shellAt(1440, "/corpus");
    const layout = useLayoutStore();
    const handle = wrapper.findAllComponents(ResizableHandle).at(-1)!;
    handle.vm.$emit("dragging", true);
    expect(layout.heldYield).toBe(false);
    handle.vm.$emit("dragging", false);
    expect(layout.heldYield).toBeNull();
    layout.holdYield(true);
    layout.setWidth(layout.width);
    expect(layout.heldYield).toBe(false);
    layout.setWidth(1300);
    expect(layout.heldYield).toBeNull();
  });

  it("keeps the side pane's minimum and the flexible pane's in the work column, under which the console sits", async () => {
    await shellAt(1440, "/corpus");
    const layout = useLayoutStore();
    expect(layout.sideShown).toBe(true);
    expect(layout.workMin).toBe(200 + 1 + 380);
    expect(document.querySelector("[data-work-column] [data-console]")).not.toBeNull();
    expect(document.querySelector("[data-work-column] [data-pane='agent']")).toBeNull();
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

  it("folds the corpus menu to its icons, expands it to focus it with Ctrl+Shift+1, and focuses the view with 2", async () => {
    localStorage.setItem("chitragupta.layout.corpus.menu.collapsed", "true");
    await shellAt(1440, "/corpus");
    expect(document.querySelector('[aria-label="Corpus, icons"]')).not.toBeNull();
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(useLayoutStore().collapsed.menu).toBe(false);
    expect(document.activeElement).toBe(pane("menu"));
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(document.activeElement).toBe(pane("view"));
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
    expect(document.activeElement?.textContent).toBe("Search");
    pane("view").focus();
    await visit(router, "/corpus?q=twin");
    expect(document.activeElement).toBe(pane("view"));
  });

  it("records the corpus screen's last URL", async () => {
    const { router } = await shellAt(1440);
    await visit(router, "/corpus?q=twin");
    expect(useShellStore().explorerPath).toBe("/corpus/search?q=twin");
    await visit(router, "/corpus/doctor");
    expect(useShellStore().explorerPath).toBe("/corpus/doctor");
  });
});

describe("the tabs below 900px", () => {
  it("shows Home, Corpus and Agent on the landing and the reader, the Agent last, and goes Home from the reader", async () => {
    const { router } = await shellAt(375);
    expect(tabs()).toEqual(["Home", "Corpus", "Agent"]);
    expect(tab("Home").getAttribute("aria-selected")).toBe("true");
    await visit(router, `/paper/${OVERVIEW}`);
    tab("Home").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.name).toBe("landing");
  });

  it("goes to the Agent and back through the route, and to the other screen by a link", async () => {
    const { router } = await shellAt(375);
    useShellStore().explorerPath = "/corpus/search?q=twin";
    tab("Agent").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("agent");
    expect(tab("Agent").getAttribute("aria-selected")).toBe("true");
    tab("Home").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.fullPath).toBe("/");
    tab("Corpus").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/search?q=twin");
    expect(tabs()).toEqual(["Corpus", "View", "Agent"]);
    expect(tab("View").getAttribute("aria-selected")).toBe("true");
    tab("Corpus").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("corpus");
    expect(document.querySelector('[data-corpus-menu] [aria-current="page"]')?.textContent).toBe("Search");
  });

  it("shows the Agent tab for Ctrl+Shift+3, the menu's for Ctrl+Shift+1 and the view's for Ctrl+Shift+2", async () => {
    const { router } = await shellAt(375, "/corpus");
    key({ code: "Digit3", key: "#", ctrlKey: true, shiftKey: true });
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("agent");
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("corpus");
    expect(document.activeElement).toBe(pane("menu"));
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(router.currentRoute.value.query.pane).toBeUndefined();
    expect(document.activeElement).toBe(pane("view"));
  });

  it("marks the Agent tab while the agent waits", async () => {
    await shellAt(375, "/corpus");
    const { useAgentStore } = await import("@/stores/agent");
    useAgentStore().$patch({ pending: [{ seq: 1 } as never] });
    await settle();
    expect(document.querySelector("[data-waiting-dot]")).not.toBeNull();
  });
});
