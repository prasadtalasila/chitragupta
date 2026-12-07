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

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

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
  it("shows the brand, the project and the version from the status", async () => {
    await mountWithApp(TopBar);
    const connection = useConnectionStore();
    connection.$patch({ project: "demo", version: "7.7.9" });
    useLayoutStore().setWidth(1440);
    await nextTick();
    const header = document.querySelector("header") as HTMLElement;
    await settle();
    expect(header.textContent).toContain("chitragupta");
    expect(header.textContent).toContain("demo");
    expect(header.textContent).toContain("7.7.9");
    expect(header.textContent).not.toContain("reading only");
    expect(header.querySelector("[role=status] .sr-only")).toBeNull();
    expect(button("Theme: system")).toBeDefined();
  });

  it("moves the theme into a menu sheet below 900px, loaded on first open", async () => {
    await mountWithApp(TopBar);
    useLayoutStore().setWidth(375);
    await nextTick();
    const header = document.querySelector("header") as HTMLElement;
    expect(button("Theme: system")).toBeUndefined();
    expect(header.querySelector("[role=status] .sr-only")?.textContent).toBe("Connecting");
    button("Menu").click();
    await settle();
    expect(useShellStore().menuOpen).toBe(true);
    const sheet = document.querySelector('[role="dialog"]') as HTMLElement;
    expect(sheet.textContent).not.toContain("reading only");
    expect(sheet.querySelector('[aria-label="Theme: system"]')).not.toBeNull();
    button("Close").click();
    await settle();
    expect(useShellStore().menuOpen).toBe(false);
  });
});

describe("ThemeToggle", () => {
  it("is named for the current mode, cycles on click and shows its name in a tooltip on focus", async () => {
    await mountWithApp(ThemeToggle);
    const toggle = document.querySelector("button") as HTMLButtonElement;
    expect(toggle.getAttribute("aria-label")).toBe("Theme: system");
    toggle.click();
    await nextTick();
    expect(useThemeStore().mode).toBe("light");
    expect(toggle.getAttribute("aria-label")).toBe("Theme: light");
    toggle.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Theme: light");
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
