import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { Refusal } from "@/api/client";
import ConsolePane from "@/console/ConsolePane.vue";
import { logged, useConsoleStore } from "@/stores/console";
import { CONSOLE_OPEN_KEY, useLayoutStore } from "@/stores/layout";

import { GATE } from "./steps-data";

const REFUSED = new Refusal("conflict", "", { reason: "conflict", message: "The draft changed on disk.", exit_code: 1 });

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
});

describe("a quiet run", () => {
  it("logs a run without opening the console when asked not to", async () => {
    const layout = useLayoutStore();
    layout.setConsoleOpen(false);
    await logged("draft gate", Promise.resolve(GATE), { open: false });
    await expect(logged("draft gate", Promise.reject(REFUSED), { open: false })).rejects.toBe(REFUSED);
    expect(useConsoleStore().entries).toHaveLength(2);
    expect(layout.consoleShown).toBe(false);
    expect(useConsoleStore().unread).toBe(true);
  });

  it("opens the console for a run with nowhere else to answer, without keeping that as the person's choice", async () => {
    const layout = useLayoutStore();
    await logged("doctor", Promise.resolve(GATE));
    expect(layout.consoleShown).toBe(true);
    expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBeNull();
    layout.setConsoleOpen(false);
    expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBe("false");
  });
});

describe("the console in a new browser", () => {
  it.each([[null, false], ["true", true], ["false", false]] as const)("with %s kept starts open: %s", (kept, open) => {
    if (kept !== null) localStorage.setItem(CONSOLE_OPEN_KEY, kept);
    expect(useLayoutStore().consoleShown).toBe(open);
  });
});

describe("the console opened from a result", () => {
  it("opens at the entry asked for and gives it the focus, without keeping the choice, even once it was cleared", async () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    const wrapper = mount(ConsolePane, { attachTo: document.body });
    const store = useConsoleStore();
    const first = store.payload(GATE, false);
    store.payload(GATE, false);
    store.reveal(first);
    await nextTick();
    await nextTick();
    expect(useLayoutStore().consoleShown).toBe(true);
    expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBeNull();
    expect(document.activeElement).toBe(wrapper.get(`[data-entry="${first}"]`).element);
    expect(scrolled).toHaveBeenCalledOnce();
    useLayoutStore().setConsoleOpen(false);
    store.clear();
    store.reveal(first);
    await nextTick();
    await nextTick();
    expect(useLayoutStore().consoleShown).toBe(true);
    expect(scrolled).toHaveBeenCalledOnce();
  });
});
