import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, nextTick, ref } from "vue";

import DetailPopup from "@/panes/DetailPopup.vue";
import { type Box, leastShift, useClearOfPopup } from "@/panes/popup";

import { stubResizeObserver } from "./helpers";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubResizeObserver();
  setActivePinia(createPinia());
});
afterEach(() => (document.body.innerHTML = ""));

const at = (selector: string) => document.querySelector(selector) as HTMLElement;
const dialog = () => at('[role="dialog"]');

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
    const wrapper = mount(DetailPopup, { props: { open: true, label: "Holm 2017", choice: "W1" }, slots: { default: () => h(Canvas) }, attachTo: document.body });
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
    await wrapper.setProps({ open: false });
    node.value = [{ x1: 100, y1: 280, x2: 140, y2: 320 }];
    observer.resize(at("[data-canvas]"), 390);
    expect(pan).toHaveBeenCalledTimes(1);
    await wrapper.setProps({ open: true });
    await nextTick();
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

  it("stays where it is while a paper read covers it, and is brought clear again after", async () => {
    const { wrapper, pan } = await canvasBehind({ host: 270 });
    await wrapper.setProps({ reading: "sample_dt_factory_2022" });
    observer.resize(dialog(), 390);
    expect([at("[data-popup-view]").scrollTop, pan.mock.calls.length]).toEqual([0, 0]);
    await wrapper.setProps({ reading: null });
    observer.resize(dialog(), 390);
    expect(pan).toHaveBeenCalledWith({ x: 0, y: -28 });
  });
});
