import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import ConnectionIndicator from "@/shell/ConnectionIndicator.vue";
import ThemeToggle from "@/shell/ThemeToggle.vue";
import TopBar from "@/shell/TopBar.vue";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import { useThemeStore } from "@/stores/theme";

import { mountWithApp, stubResizeObserver, systemTheme, unmountAll } from "./helpers";

async function settle() {
  await flushPromises();
  await vi.dynamicImportSettled();
  await flushPromises();
  await nextTick();
}

function button(name: string): HTMLButtonElement {
  const found = [...document.querySelectorAll("button")].find(
    (candidate) => (candidate.getAttribute("aria-label") ?? candidate.textContent?.trim()) === name,
  );
  return found as HTMLButtonElement;
}

beforeEach(() => {
  stubResizeObserver();
  localStorage.clear();
  setActivePinia(createPinia());
});

afterEach(unmountAll);

describe("TopBar", () => {
  it.each([1440, 375])("shows the name once, then the version, at %ipx, and the place in its stead at 375px", async (width) => {
    await mountWithApp(TopBar);
    useConnectionStore().$patch({ project: "demo", version: "7.7.9" });
    useLayoutStore().setWidth(width);
    await settle();
    await settle();
    const header = document.querySelector("header") as HTMLElement;
    const text = (header.textContent ?? "").trim();
    if (width === 1440) expect(text).toMatch(/^chitragupta\s*v7\.7\.9/);
    else expect(text).toMatch(/^Home, choose a place/);
    expect(text).not.toContain("demo");
    expect(text.match(/chitragupta/g)?.length ?? 0).toBe(width === 1440 ? 1 : 0);
    expect(text).not.toContain("reading only");
    if (width === 1440) {
      expect(header.querySelector("[role=status] .sr-only")).toBeNull();
      expect(button("Use the dark theme")).toBeDefined();
    }
  });

  it("shows a version that is not a number as it is", async () => {
    await mountWithApp(TopBar);
    useConnectionStore().$patch({ project: "demo", version: "unknown" });
    useLayoutStore().setWidth(1440);
    await settle();
    expect((document.querySelector("header")?.textContent ?? "").trim()).toMatch(/^chitragupta\s*unknown/);
  });

  it.each([1440, 1024])("keeps the folder name and the version in the home link's title at %ipx", async (width) => {
    await mountWithApp(TopBar);
    useConnectionStore().$patch({ project: "demo", version: "7.7.9" });
    useLayoutStore().setWidth(width);
    await settle();
    const home = document.querySelector('header a[href="#/"]') as HTMLAnchorElement;
    expect(home.getAttribute("title")).toBe("Home · demo · v7.7.9");
  });

  it.each([
    [1399, false],
    [1400, true],
  ])("at %ipx shows the version beside the name: %s", async (width, shown) => {
    await mountWithApp(TopBar);
    useConnectionStore().$patch({ project: "demo", version: "7.7.9" });
    useLayoutStore().setWidth(width);
    await settle();
    expect((document.querySelector("header") as HTMLElement).textContent?.includes("v7.7.9")).toBe(shown);
  });

  it("names the home link without a version until one is known", async () => {
    await mountWithApp(TopBar);
    useConnectionStore().$patch({ project: "demo", version: "" });
    useLayoutStore().setWidth(1440);
    await settle();
    expect(document.querySelector('header a[href="#/"]')?.getAttribute("title")).toBe("Home · demo");
  });

  it("moves the theme into a menu sheet below 900px, loaded on first open", async () => {
    await mountWithApp(TopBar);
    useLayoutStore().setWidth(375);
    await nextTick();
    const header = document.querySelector("header") as HTMLElement;
    expect(button("Use the dark theme")).toBeUndefined();
    expect(header.querySelector("[role=status] .sr-only")?.textContent).toBe("Connecting");
    button("Menu").click();
    await settle();
    expect(useShellStore().menuOpen).toBe(true);
    const sheet = document.querySelector('[role="dialog"]') as HTMLElement;
    expect(sheet.textContent).not.toContain("reading only");
    expect(sheet.querySelector('[aria-label="Use the dark theme"]')).not.toBeNull();
    button("Close").click();
    await settle();
    expect(useShellStore().menuOpen).toBe(false);
  });
});

describe("ThemeToggle", () => {
  it.each([
    [false, "Use the dark theme", "Use the light theme"],
    [true, "Use the light theme", "Use the dark theme"],
  ])("is named for the theme a press gives, and shows its name in a tooltip on focus (dark system: %s)", async (dark, first, then) => {
    systemTheme(dark);
    await mountWithApp(ThemeToggle);
    const toggle = document.querySelector("button") as HTMLButtonElement;
    expect(toggle.getAttribute("aria-label")).toBe(first);
    toggle.click();
    await nextTick();
    expect(useThemeStore().dark).toBe(!dark);
    expect(toggle.getAttribute("aria-label")).toBe(then);
    toggle.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(then);
  });
});

describe("ConnectionIndicator", () => {
  it.each([
    ["connecting", "Connecting"],
    ["connected", "Connected"],
    ["offline", "Offline"],
  ] as const)("says %s with a text label", async (link, label) => {
    const pinia = createPinia();
    setActivePinia(pinia);
    useConnectionStore().link = link;
    const indicator = mount(ConnectionIndicator, { global: { plugins: [pinia] } });
    expect(indicator.text()).toBe(label);
    expect(indicator.attributes("role")).toBe("status");
  });
});

describe("the status on mount", () => {
  it("is not fetched by the top bar itself", async () => {
    const spy = vi.spyOn(client, "getStatus");
    await mountWithApp(TopBar);
    expect(spy).not.toHaveBeenCalled();
  });
});
