import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { offered, pick, pressHandle } from "./handle-press";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

function shellRoot(): HTMLElement {
  return document.querySelector("body [data-tier]") as HTMLElement;
}

async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}

const OVERVIEW = "sample_dt_overview_2024";
let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
});

afterEach(unmountAll);

async function shellAt(width: number, at: string) {
  await mountWithApp(AppShell, {}, at);
  observer.resize(shellRoot(), width);
  await settle();
}

describe("the menu of a pane's own handle", () => {
  it.each([
    ["/corpus", "Resize the corpus menu", "menu", 240],
    [`/paper/${OVERVIEW}`, "Resize results list", "list", 260],
    ["/", "Resize Agent pane", "agent", 380],
  ] as const)("puts %s's pane back to its default width by Reset width on %s", async (path, name, side, px) => {
    localStorage.setItem(side === "agent" ? "chitragupta.layout.agent" : `chitragupta.layout.${side === "list" ? "reader" : "corpus"}.${side}`, "300");
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1440, height: 800 } as DOMRect);
    await shellAt(1440, path);
    for (const group of document.querySelectorAll("[data-panel-group-id]:not([data-panel])")) observer.resize(group, 1440);
    await settle();
    const handle = document.querySelector(`[aria-label="${name}"]`)!;
    await pressHandle(handle);
    await pressHandle(handle);
    handle.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await settle();
    expect(useLayoutStore().widths[side]).toBe(300);
    expect(offered()).toEqual(["Reset width", "Hide pane"]);
    await pick("Reset width");
    expect([useLayoutStore().widths[side], document.activeElement]).toEqual([px, handle]);
  });

  it("takes no focus from the late mousedown of a touch, which would close the menu", async () => {
    await shellAt(1440, "/");
    const handle = document.querySelector('[aria-label="Resize Agent pane"]')!;
    const mousedown = new MouseEvent("mousedown", { bubbles: true, cancelable: true, clientX: 9_000 });
    handle.dispatchEvent(mousedown);
    expect(mousedown.defaultPrevented).toBe(true);
  });

  it.each([
    ["/corpus", "Resize the corpus menu", "menu"],
    ["/", "Resize Agent pane", "agent"],
  ] as const)("on %s, Hide pane on %s folds it and Show pane brings it back, the focus staying on the handle", async (path, name, side) => {
    await shellAt(1440, path);
    const handle = document.querySelector(`[aria-label="${name}"]`)!;
    await pressHandle(handle);
    await pick("Hide pane");
    expect([useLayoutStore().collapsed[side], document.activeElement]).toEqual([true, handle]);
    await pressHandle(handle, [900]);
    expect(offered()).toEqual(["Reset width", "Show pane"]);
    await pick("Show pane");
    expect([useLayoutStore().collapsed[side], document.activeElement]).toEqual([false, handle]);
  });

  it("offers a pane folded for want of room its drawer, and its default width to make the room", async () => {
    localStorage.setItem("chitragupta.layout.corpus.menu", "900");
    await shellAt(1440, "/corpus");
    const layout = useLayoutStore();
    expect(layout.yielded).toBe(true);
    const handle = document.querySelector('[aria-label="Resize the corpus menu"]')!;
    await pressHandle(handle);
    expect(offered()).toEqual(["Reset width", "Show pane"]);
    await pick("Show pane");
    expect([useShellStore().corpusDrawerOpen, layout.collapsed.menu]).toEqual([true, false]);
    useShellStore().corpusDrawerOpen = false;
    await settle();
    await pressHandle(handle, [900]);
    await pick("Reset width");
    expect([layout.widths.menu, layout.yielded]).toEqual([240, false]);
  });

  it("closes with the handle when a narrower window takes it, the focus going to the heading", async () => {
    await shellAt(1440, "/corpus");
    await pressHandle(document.querySelector('[aria-label="Resize the corpus menu"]')!);
    window.dispatchEvent(new Event("resize"));
    observer.resize(shellRoot(), 1024);
    await settle();
    await new Promise((done) => setTimeout(done, 10));
    expect([offered(), document.activeElement]).toEqual([[], document.querySelector("[data-screen-heading]")]);
  });
});
