import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, nextTick } from "vue";

import ConsolePane from "@/console/ConsolePane.vue";
import { CONSOLE_HEIGHT_KEY, CONSOLE_MIN, CONSOLE_OPEN_KEY, useLayoutStore } from "@/stores/layout";

import { stubResizeObserver } from "./helpers";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  localStorage.setItem(CONSOLE_OPEN_KEY, "true");
  observer = stubResizeObserver();
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

function column() {
  const wrapper = mount({ render: () => h("div", { "data-work-column": "" }, [h(ConsolePane)]) }, { attachTo: document.body });
  const found = wrapper.get("[data-work-column]").element;
  return { wrapper, resize: (px: number) => observer.resize(found, 800, px) };
}

describe("the console's height in a short work column", () => {
  it("draws a height saved on a tall window at most half a short column, and resizes no higher", async () => {
    localStorage.setItem(CONSOLE_HEIGHT_KEY, "700");
    setActivePinia(createPinia());
    const { wrapper, resize } = column();
    await nextTick();
    resize(500);
    await nextTick();
    const log = wrapper.get("[role='log']").element as HTMLElement;
    const handle = wrapper.get("[data-console-handle]");
    expect(log.style.height).toBe("250px");
    expect(handle.attributes("aria-valuenow")).toBe("250");
    expect(handle.attributes("aria-valuemax")).toBe("250");
    await handle.trigger("keydown", { key: "ArrowUp" });
    expect(useLayoutStore().consoleHeight).toBe(250);
    await handle.trigger("keydown", { key: "ArrowDown" });
    expect(useLayoutStore().consoleHeight).toBe(234);
    resize(100);
    await nextTick();
    expect(log.style.height).toBe(`${CONSOLE_MIN}px`);
    resize(2000);
    await nextTick();
    expect(log.style.height).toBe("234px");
  });

  it("keeps a saved height until the column is measured", () => {
    localStorage.setItem(CONSOLE_HEIGHT_KEY, "700");
    setActivePinia(createPinia());
    const layout = useLayoutStore();
    expect(layout.consoleShownHeight).toBe(700);
    layout.setConsoleHeight(900);
    expect(layout.consoleHeight).toBe(900);
  });
});
