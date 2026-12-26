import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, nextTick, ref } from "vue";

import DetailPopup from "@/panes/DetailPopup.vue";
import { type Box, leastShift, useClearOfPopup } from "@/panes/popup";
import { useLayoutStore } from "@/stores/layout";

import { stubResizeObserver } from "./helpers";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubResizeObserver();
  setActivePinia(createPinia());
});
afterEach(() => (document.body.innerHTML = ""));

const TABLE = '<button id="row">Row</button><table data-view-focus tabindex="-1"></table>';

function popupWith({ open = false, behind = TABLE, outside = "" } = {}) {
  const pane = document.createElement("section");
  pane.dataset.pane = "view";
  document.body.innerHTML = outside;
  document.body.append(pane);
  const wrapper = mount(DetailPopup, { props: { open, label: "digital twin" }, slots: { default: behind, details: '<button id="inside">Inside</button>' }, attachTo: pane });
  return { wrapper, closes: () => wrapper.emitted("close")?.length ?? 0 };
}

const at = (selector: string) => document.querySelector(selector) as HTMLElement;
const dialog = () => at('[role="dialog"]');
const body = () => at("[data-popup-body]");
const scrim = () => at("[data-popup-scrim]");
const esc = (target: HTMLElement) => target.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));

function press(detail: number): void {
  scrim().dispatchEvent(new Event("pointerdown", { bubbles: true }));
  scrim().dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
  scrim().dispatchEvent(new MouseEvent("click", { bubbles: true, detail }));
}

async function show(wrapper: ReturnType<typeof popupWith>["wrapper"], open: boolean) {
  await wrapper.setProps({ open });
  await nextTick();
}

describe("DetailPopup", () => {
  it("is a dialog named by its label and takes the focus on opening", async () => {
    const { wrapper } = popupWith();
    expect(dialog()).toBeNull();
    await show(wrapper, true);
    expect(dialog().getAttribute("aria-label")).toBe("digital twin");
    expect(dialog().querySelector("h2")?.textContent).toBe("digital twin");
    expect(dialog().hasAttribute("aria-modal")).toBe(false);
    expect(body().tabIndex).toBe(0);
    expect(document.activeElement).toBe(body());
  });

  it("makes the view behind inert while open", async () => {
    const { wrapper } = popupWith();
    for (const open of [true, false]) {
      await show(wrapper, open);
      expect(at("#row").closest("[inert]") !== null).toBe(open);
    }
    expect(dialog()).toBeNull();
  });

  it("closes by its button, by Esc and by a press on the view behind, once each", async () => {
    const now = vi.spyOn(performance, "now").mockReturnValue(1_000);
    const { closes } = popupWith({ open: true });
    now.mockReturnValue(1_301);
    const heard = vi.fn();
    document.body.addEventListener("keydown", heard);
    at('[aria-label="Close"]').click();
    expect(closes()).toBe(1);
    esc(at("#inside"));
    expect(closes()).toBe(2);
    expect(heard).not.toHaveBeenCalled();
    document.body.removeEventListener("keydown", heard);
    press(1);
    expect(closes()).toBe(3);
  });

  it("stays open on the second press of the double-click or double tap that opened it, and on the click a touch on the view makes up", () => {
    const now = vi.spyOn(performance, "now").mockReturnValue(1_000);
    const { closes } = popupWith({ open: true });
    press(1);
    now.mockReturnValue(1_400);
    press(2);
    scrim().dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
    expect(closes()).toBe(0);
  });

  it("gives the focus back to what had it, else to the view", async () => {
    const { wrapper } = popupWith();
    at("#row").focus();
    await show(wrapper, true);
    await show(wrapper, false);
    expect(document.activeElement).toBe(at("#row"));
    await show(wrapper, true);
    at("#row").remove();
    await show(wrapper, false);
    expect(document.activeElement).toBe(at("[data-view-focus]"));
    (document.activeElement as HTMLElement).blur();
    await show(wrapper, true);
    at("[data-view-focus]").remove();
    await show(wrapper, false);
    expect(document.activeElement).toBe(at("[data-popup-view]"));
  });

  it("leaves the focus in a box being typed in outside the pane, on opening and on closing", async () => {
    const { wrapper } = popupWith({ outside: '<textarea id="prompt"></textarea>' });
    at("#prompt").focus();
    await show(wrapper, true);
    expect(document.activeElement).toBe(at("#prompt"));
    await show(wrapper, false);
    expect(document.activeElement).toBe(at("#prompt"));
  });

  it("takes the focus from a box in its own pane", async () => {
    const { wrapper } = popupWith({ behind: '<input id="find">' });
    at("#find").focus();
    await show(wrapper, true);
    expect(document.activeElement).toBe(body());
  });

  it("starts a new choice at its top, with the focus where the keys scroll it", async () => {
    const { wrapper } = popupWith({ open: true, outside: '<textarea id="prompt"></textarea>' });
    at("#inside").focus();
    body().scrollTop = 40;
    await wrapper.setProps({ label: "anomaly detection" });
    expect([body().scrollTop, document.activeElement]).toEqual([0, body()]);
    at("#prompt").focus();
    await wrapper.setProps({ label: "topic-0" });
    expect(document.activeElement).toBe(at("#prompt"));
    await show(wrapper, false);
    await wrapper.setProps({ label: "" });
    expect(dialog()).toBeNull();
  });

  it("is at the right from 1200px and at the bottom below, at most half the pane's height", async () => {
    const layout = useLayoutStore();
    popupWith({ open: true });
    const tiers = [[1440, ["right-2", "w-96"], "bottom-2"], [1024, ["inset-x-2", "bottom-2", "max-h-1/2"], "right-2"], [390, ["inset-x-2", "bottom-2", "max-h-1/2"], "right-2"]] as const;
    for (const [width, has, lacks] of tiers) {
      layout.setWidth(width);
      await nextTick();
      expect([...dialog().classList]).toEqual(expect.arrayContaining([...has]));
      expect(dialog().classList).not.toContain(lacks);
    }
  });
});

const VIEW: Box = { x1: 0, y1: 0, x2: 800, y2: 600 };
const RIGHT: Box = { x1: 500, y1: 10, x2: 790, y2: 300 };

describe("the least move out from under the popup", () => {
  it("is none for a box beside, above or below it", () => {
    const free: Box[] = [{ x1: 400, y1: 50, x2: 500, y2: 90 }, { x1: 790, y1: 50, x2: 799, y2: 90 }, { x1: 600, y1: 0, x2: 640, y2: 10 }, { x1: 600, y1: 300, x2: 640, y2: 340 }];
    for (const box of free) expect(leastShift(box, RIGHT, VIEW)).toEqual({ x: 0, y: 0 });
  });

  it("brings a box outside the view into it, past the popup", () => {
    expect(leastShift({ x1: -20, y1: 580, x2: 20, y2: 620 }, RIGHT, VIEW)).toEqual({ x: 20, y: -20 });
    expect(leastShift({ x1: 780, y1: 100, x2: 820, y2: 140 }, RIGHT, VIEW)).toEqual({ x: -20, y: 208 });
  });

  it("goes the shorter way that stays in the view, and there is none without room", () => {
    expect(leastShift({ x1: 510, y1: 100, x2: 550, y2: 140 }, RIGHT, VIEW)).toEqual({ x: -58, y: 0 });
    expect(leastShift({ x1: 700, y1: 260, x2: 740, y2: 290 }, RIGHT, VIEW)).toEqual({ x: 0, y: 48 });
    expect(leastShift({ x1: 10, y1: 100, x2: 50, y2: 140 }, VIEW, VIEW)).toBeNull();
    expect(leastShift({ x1: 0, y1: 100, x2: 801, y2: 140 }, RIGHT, VIEW)).toBeNull();
    expect(leastShift({ x1: 0, y1: 0, x2: 40, y2: 601 }, RIGHT, VIEW)).toBeNull();
  });
});

describe("a canvas behind the popup", () => {
  async function canvasBehind(tops: { host: number }) {
    const node = ref<Box[]>([{ x1: 100, y1: 280, x2: 140, y2: 320 }]);
    const pan = vi.fn();
    const Canvas = defineComponent({
      setup() {
        const host = ref<HTMLElement | null>(null);
        const clear = useClearOfPopup(host, () => node.value, pan);
        return { host, clear };
      },
      render: () => h("div", { ref: "host", "data-canvas": "" }),
    });
    const rects: Record<string, [number, number, number, number]> = { "[data-detail-popup]": [0, 300, 390, 600], "[data-popup-view]": [0, 0, 390, 600] };
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      const key = Object.keys(rects).find((selector) => this.matches(selector));
      const [left, top, right, bottom] = key ? rects[key]! : [0, tops.host - at("[data-popup-view]").scrollTop, 390, tops.host + 400];
      return { left, top, right, bottom } as DOMRect;
    });
    const wrapper = mount(DetailPopup, { props: { open: true, label: "Holm 2017" }, slots: { default: () => h(Canvas) }, attachTo: document.body });
    await nextTick();
    return { wrapper, pan, node };
  }

  it("is moved when the popup opens or grows over the chosen node, and not once it is clear, shut or gone", async () => {
    const { wrapper, pan, node } = await canvasBehind({ host: 0 });
    observer.resize(dialog(), 390);
    expect(pan.mock.calls).toEqual([[{ x: 0, y: -28 }]]);
    node.value = [{ x1: 100, y1: 200, x2: 140, y2: 240 }];
    observer.resize(dialog(), 390);
    node.value = [];
    observer.resize(dialog(), 390);
    await show(wrapper, false);
    node.value = [{ x1: 100, y1: 280, x2: 140, y2: 320 }];
    observer.resize(at("[data-canvas]"), 390);
    expect(pan).toHaveBeenCalledTimes(1);
    await show(wrapper, true);
    observer.resize(dialog(), 390);
    expect(pan).toHaveBeenCalledTimes(2);
    wrapper.unmount();
  });

  it("is scrolled up first where the toolbar leaves it no room above the popup", async () => {
    const { pan } = await canvasBehind({ host: 270 });
    observer.resize(dialog(), 390);
    expect(at("[data-popup-view]").scrollTop).toBe(270);
    expect(pan).toHaveBeenCalledWith({ x: 0, y: -28 });
  });

  it("stays where it is when no move would help", async () => {
    const { pan, node } = await canvasBehind({ host: 0 });
    node.value = [{ x1: 0, y1: 0, x2: 390, y2: 590 }];
    observer.resize(dialog(), 390);
    expect(pan).not.toHaveBeenCalled();
  });
});
