import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { BOOK, bookServer } from "./book-data";
import { explorerServer } from "./explorer-data";
import { mountWithApp, type stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

const SCREENS = [
  { name: "Corpus", pane: "menu", arrow: "Show the corpus menu", groups: 5 },
  { name: "Steps", pane: "rail", arrow: "Show the draft steps", groups: 5 },
  { name: "Pipeline", pane: "subway", arrow: "Show the book pipeline", groups: 0 },
] as const;

async function resize(width: number): Promise<void> {
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await vi.dynamicImportSettled();
  await settle();
}

async function open(pane: string, width: number): Promise<void> {
  if (pane === "rail") {
    await stepsAt(observer, width);
    return;
  }
  if (pane === "menu") explorerServer();
  else bookServer({});
  await mountWithApp(AppShell, {}, pane === "menu" ? "/corpus/search" : `/book/${BOOK}`);
  await resize(width);
  await resize(width);
}

async function fold(pane: "menu" | "rail" | "subway"): Promise<void> {
  useLayoutStore().setCollapsed(pane, true);
  await settle();
}

function named(label: string): HTMLButtonElement | null {
  return document.querySelector(`button[aria-label="${label}"]`);
}

async function press(found: HTMLElement | null): Promise<void> {
  found!.click();
  await settle();
}

function icon(group: string): HTMLElement | null {
  return document.querySelector(`[data-group-icon="${group}"]`);
}

function groupsIn(root: ParentNode | null): number {
  return root!.querySelectorAll("section[data-group]").length;
}

function paneOf(pane: string): HTMLElement {
  return document.querySelector(`[data-pane="${pane}"]`) as HTMLElement;
}

describe.each(SCREENS)("the folded $name pane", ({ pane, arrow, groups }) => {
  it("opens from the arrow above its icons on a wide window, with every group and the focus", async () => {
    await open(pane, 1440);
    expect(named(arrow)).toBeNull();
    await fold(pane);
    expect(named(arrow)!.parentElement!.querySelector("button")).toBe(named(arrow));
    await press(named(arrow));
    expect(useLayoutStore().collapsed[pane]).toBe(false);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(groupsIn(paneOf(pane))).toBe(groups);
    expect(document.activeElement).toBe(paneOf(pane));
  });

  it("opens the whole pane in the drawer from the arrow on a medium window", async () => {
    await open(pane, 1024);
    await press(named(arrow));
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    expect(document.querySelector(`[role="dialog"] [data-pane="${pane}"]`)).not.toBeNull();
    expect(groupsIn(document.querySelector('[role="dialog"]'))).toBe(groups);
  });
});

describe.each([
  { pane: "menu", group: "citations", first: '[data-view-id="citations-table"]', here: "papers", current: '[data-view-id="search"]' },
  { pane: "rail", group: "review", first: '[data-step-id="checks"]', here: "draft", current: '[data-step-id="content"]' },
] as const)("an icon of the folded $pane pane", ({ pane, group, first, here, current }) => {
  it("opens the full pane at its group on a wide window, with every group listed", async () => {
    await open(pane, 1440);
    await fold(pane);
    await press(icon(group));
    expect(useLayoutStore().collapsed[pane]).toBe(false);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(groupsIn(paneOf(pane))).toBe(5);
    expect(document.activeElement).toBe(paneOf(pane).querySelector(first));
  });

  it("lands on the open entry where its group holds it", async () => {
    await open(pane, 1440);
    await fold(pane);
    await press(icon(here));
    expect(document.activeElement).toBe(paneOf(pane).querySelector(current));
  });

  it("leaves no filter behind when the window widens with one group's drawer open", async () => {
    await open(pane, 1024);
    await press(icon(group));
    expect(groupsIn(document.querySelector('[role="dialog"]'))).toBe(1);
    await resize(1440);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(groupsIn(paneOf(pane))).toBe(5);
  });

  it("leaves no filter behind when a wide window gives the pane its room back", async () => {
    localStorage.setItem("chitragupta.layout.agent", "700");
    await open(pane, 1280);
    expect([useLayoutStore().tier, useLayoutStore().yielded]).toEqual(["wide", true]);
    await press(icon(group));
    expect(groupsIn(document.querySelector('[role="dialog"]'))).toBe(1);
    await resize(1800);
    expect([useLayoutStore().tier, useLayoutStore().yielded]).toEqual(["wide", false]);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(groupsIn(paneOf(pane))).toBe(5);
  });
});
