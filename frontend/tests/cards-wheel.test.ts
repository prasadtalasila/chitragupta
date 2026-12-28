import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { kind, notes, one, panel, scroller, unmountEach } from "./cards-data";
import { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";

const BOX = 400;
const LIST = '[aria-label="Cards"]';
const shift = () => Number(/translateY\((-?[\d.]+)px\)/.exec(one(LIST).style.transform)![1]);
const box = () => one(LIST).parentElement!;

describe("moving the cards beside a text with the wheel or a finger", () => {
  let observer: ReturnType<typeof stubResizeObserver>;
  let scrolled: number;
  let text: number;
  let cards: number;

  beforeEach(() => {
    observer = stubResizeObserver();
    [scrolled, text, cards] = [0, 100, 700];
    Object.defineProperty(scroller, "scrollTop", { configurable: true, get: () => scrolled, set: (to: number) => (scrolled = Math.min(Math.max(to, 0), text)) });
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      const group = this.matches("[data-card-group]:last-child");
      return { top: 0, bottom: group ? cards + shift() : BOX, height: BOX } as DOMRect;
    });
  });

  afterEach(() => {
    unmountEach();
    document.body.innerHTML = "";
    localStorage.clear();
    delete (scroller as Partial<HTMLElement>).scrollTop;
  });

  async function opened(text: HTMLElement | null = scroller): Promise<void> {
    const { wrapper } = panel([kind("Notes", notes())]);
    await wrapper.setProps({ scroller: text });
    await settle();
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
  }

  async function wheel(deltaY: number, more: WheelEventInit = {}): Promise<void> {
    box().dispatchEvent(new WheelEvent("wheel", { deltaY, bubbles: true, ...more }));
    await settle();
  }

  async function finger(...ys: number[]): Promise<void> {
    for (const [index, clientY] of ys.entries()) box().dispatchEvent(Object.assign(new Event(index ? "touchmove" : "touchstart", { bubbles: true }), { touches: [{ clientY }] }));
    await settle();
  }

  it("scrolls the text with them, then moves the cards alone until the last one shows whole, and back", async () => {
    await opened();
    await wheel(60);
    expect([scrolled, shift()]).toEqual([60, -60]);
    await wheel(3000);
    expect([scrolled, shift()]).toEqual([100, -304]);
    await wheel(3000);
    expect(shift()).toBe(-304);
    await wheel(-250);
    expect([scrolled, shift()]).toEqual([54, -54]);
    await wheel(-3000);
    expect([scrolled, shift()]).toEqual([0, 0]);
  });

  it("scrolls a text that is longer than its cards to its own end", async () => {
    [text, cards] = [900, 300];
    await opened();
    await wheel(3000);
    expect([scrolled, shift()]).toEqual([900, -900]);
  });

  it("follows a finger as it goes", async () => {
    await opened();
    await finger(300, 260, 200);
    expect([scrolled, shift()]).toEqual([100, -100]);
    await finger(300, 100);
    expect(shift()).toBe(-300);
  });

  it("moves nothing where there is no card, or no text", async () => {
    await opened();
    one('[data-type-chip="Notes"]').click();
    await settle();
    expect(document.querySelector("[data-card-group]")).toBeNull();
    await wheel(60);
    unmountEach();
    await opened(null);
    await wheel(60);
    expect([scrolled, shift()]).toEqual([0, 0]);
  });

  it("leaves a zoom, and cards under the text, to the browser", async () => {
    await opened();
    await wheel(60, { ctrlKey: true });
    expect(scrolled).toBe(0);
    observer.resize(one("[data-text]").parentElement!, 300);
    await settle();
    await wheel(60);
    await finger(300, 200);
    expect(scrolled).toBe(0);
  });
});
