import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";

import { mountWithApp, OUTLINE, stubResizeObserver, unmountAll } from "./helpers";

const OVERVIEW = "sample_dt_overview_2024";
const SCREENS = ["/corpus", `/paper/${OVERVIEW}?q=twin`, OUTLINE, "/book/content/drafts/twin-basics"];

function shellRoot(): HTMLElement {
  return document.querySelector("body [data-tier]") as HTMLElement;
}

function homeLink(): HTMLAnchorElement {
  return document.querySelector('header a[aria-label="chitragupta, Home"]') as HTMLAnchorElement;
}

function key(init: KeyboardEventInit, target: EventTarget = document.body): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

async function settle() {
  await vi.dynamicImportSettled();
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

async function shellAt(width: number, at: string) {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(shellRoot(), width);
  await settle();
  return mounted;
}

describe("the way home", () => {
  it("leaves the name out at 375px, where the place switcher goes home", async () => {
    await shellAt(375, "/corpus");
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector('header a[aria-label="chitragupta, Home"]')).toBeNull();
    expect(document.querySelector("header [data-place-trigger]")?.textContent).toContain("Corpus");
  });

  it.each([1440, 1024])("links the top bar's name home at %ipx, in the bar's own look", async (width) => {
    await shellAt(width, "/corpus");
    const link = homeLink();
    expect(link.textContent?.trim()).toBe("chitragupta");
    expect(link.getAttribute("href")).toBe("#/");
    expect(link.classList).toContain("font-semibold");
    expect(link.classList).toContain("inline-flex");
    expect(link.classList).toContain("hover:underline");
    expect(link.classList).not.toContain("underline");
    expect([...link.classList].filter((name) => name.startsWith("text-"))).toEqual([]);
  });

  it.each(SCREENS)("reaches the landing from %s by the name, keeping the one Agent pane", async (path) => {
    const { router } = await shellAt(1440, path);
    const agent = document.querySelector('[data-pane="agent"]');
    homeLink().click();
    await settle();
    expect(router.currentRoute.value.path).toBe("/");
    expect(document.querySelector('[data-pane="agent"]')).toBe(agent);
  });

  it.each(SCREENS)("reaches the landing from %s with Ctrl+Shift+0, from a text box too", async (path) => {
    const { router } = await shellAt(1440, path);
    const box = document.querySelector("header input") as HTMLInputElement;
    box.focus();
    const event = key({ code: "Digit0", key: ")", ctrlKey: true, shiftKey: true }, box);
    await settle();
    expect(event.defaultPrevented).toBe(true);
    expect(router.currentRoute.value.path).toBe("/");
  });

  it("folds and opens the console with Ctrl+Shift+Backquote, from a text box too", async () => {
    await shellAt(1440, "/");
    const box = document.querySelector("header input") as HTMLInputElement;
    box.focus();
    const event = key({ code: "Backquote", key: "~", ctrlKey: true, shiftKey: true }, box);
    await settle();
    expect(event.defaultPrevented).toBe(true);
    expect(useLayoutStore().consoleOpen).toBe(false);
    expect(document.querySelector("[data-console-toggle]")?.getAttribute("aria-expanded")).toBe("false");
    key({ code: "Backquote", key: "~", ctrlKey: true, shiftKey: true });
    await settle();
    expect(useLayoutStore().consoleOpen).toBe(true);
  });

  it("stays on the landing for Ctrl+Shift+0 there", async () => {
    const { router } = await shellAt(375, "/");
    const event = key({ code: "Digit0", key: ")", ctrlKey: true, shiftKey: true });
    await settle();
    expect(event.defaultPrevented).toBe(true);
    expect(router.currentRoute.value.fullPath).toBe("/");
  });
});
