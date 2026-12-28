import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { chord, kind, notes, one, panel, row, scroller, unmountEach } from "./cards-data";
import { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";

const BOX = 400;
const END = 500;
const LIST = '[aria-label="Cards"]';
const toggle = (id: string) => one(`[data-fake="${id}"] [data-row-toggle]`);
const shift = () => Number(/translateY\((-?[\d.]+)px\)/.exec(one(LIST).style.transform)![1]);

describe("bringing a card's focused control into view", () => {
  let observer: ReturnType<typeof stubResizeObserver>;
  let places: Record<string, { top: number; height: number }>;
  let scrolled: number;
  let ends: number;

  beforeEach(() => {
    observer = stubResizeObserver();
    places = { n1: { top: 100, height: 20 }, n3: { top: 600, height: 20 } };
    scrolled = 0;
    ends = END;
    Object.defineProperty(scroller, "scrollTop", { configurable: true, get: () => scrolled, set: (to: number) => (scrolled = Math.min(Math.max(to, 0), ends)) });
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      const place = places[this.closest("[data-fake]")?.getAttribute("data-fake") ?? ""];
      const [top, height] = place ? [place.top + shift(), place.height] : [0, BOX];
      return { top, bottom: top + height, height } as DOMRect;
    });
  });

  afterEach(() => {
    unmountEach();
    document.body.innerHTML = "";
    localStorage.clear();
    delete (scroller as Partial<HTMLElement>).scrollTop;
  });

  async function opened(total = 1000, extra: { scroller?: null } = {}) {
    const rows = notes();
    const found = panel([kind("Notes", rows)]);
    if (extra.scroller === null) await found.wrapper.setProps({ scroller: null });
    await settle();
    observer.resize(one("[data-text]").parentElement!, total);
    await settle();
    return { ...found, rows };
  }

  async function focus(id: string): Promise<void> {
    toggle(id).focus();
    await settle();
  }

  async function scrollText(to: number): Promise<void> {
    scroller.scrollTop = to;
    scroller.dispatchEvent(new Event("scroll"));
    await settle();
  }

  it("scrolls the text until a control below the view, or above it, shows whole with its focus ring, the cards following", async () => {
    await opened();
    await focus("n3");
    expect([scrolled, shift()]).toEqual([224, -224]);
    await scrollText(224);
    expect(shift()).toBe(-224);
    await focus("n1");
    expect([scrolled, shift()]).toEqual([96, -96]);
  });

  it("does nothing for a control already in view, or one taller than the view that fills it", async () => {
    await opened();
    await focus("n1");
    places.n3 = { top: -50, height: 600 };
    await focus("n3");
    expect([scrolled, shift()]).toEqual([0, 0]);
  });

  it("shows the start of a control taller than the view from below, and its end from above", async () => {
    await opened();
    places.n3 = { top: 450, height: 600 };
    await focus("n3");
    expect(scrolled).toBe(446);
    toggle("n3").blur();
    places.n3 = { top: 100, height: 600 };
    await scrollText(446);
    await focus("n3");
    expect(scrolled).toBe(304);
  });

  it("moves the cards alone by what the text's scroll cannot give, until the text is scrolled or focus goes elsewhere", async () => {
    ends = 100;
    await opened();
    await focus("n3");
    expect([scrolled, shift()]).toEqual([100, -224]);
    await scrollText(100);
    expect(shift()).toBe(-224);
    window.dispatchEvent(new Event("wheel"));
    await scrollText(60);
    expect(shift()).toBe(-60);
    toggle("n3").blur();
    await focus("n3");
    expect(shift()).toBe(-224);
    one("[data-cards-hide]").focus();
    await settle();
    expect(shift()).toBe(-100);
  });

  it("opens the cards level again after they were hidden while moved alone", async () => {
    ends = 100;
    await opened();
    await focus("n3");
    chord();
    await settle();
    chord();
    await settle();
    expect(shift()).toBe(-100);
  });

  it("keeps the cards where they are when focus goes nowhere, or to another control in view", async () => {
    ends = 100;
    await opened();
    await focus("n3");
    places.n1 = { top: 500, height: 20 };
    await focus("n1");
    toggle("n1").blur();
    await settle();
    expect(shift()).toBe(-224);
  });

  it("leaves the text where it is when a press gives the focus, and moves it again for a later key", async () => {
    await opened();
    toggle("n3").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await focus("n3");
    expect(scrolled).toBe(0);
    window.dispatchEvent(new MouseEvent("mouseup"));
    toggle("n3").blur();
    await focus("n3");
    expect(scrolled).toBe(224);
  });

  it("keeps the control in view when its card moves as the text is measured, and stops once the person scrolls", async () => {
    const { rows } = await opened();
    await focus("n3");
    places.n3 = { top: 700, height: 20 };
    rows.value = [...rows.value, row("n4", 60)];
    await settle();
    expect(scrolled).toBe(324);
    window.dispatchEvent(new Event("wheel"));
    places.n3 = { top: 800, height: 20 };
    rows.value = rows.value.slice(0, 3);
    await settle();
    expect(scrolled).toBe(324);
    await focus("n1");
    toggle("n1").blur();
    const before = scrolled;
    rows.value = [...rows.value, row("n4", 60)];
    await settle();
    expect(scrolled).toBe(before);
  });

  it("turns the text for one finger, and leaves a pinch to the browser", async () => {
    await opened();
    const box = one(LIST).parentElement!;
    const touch = (type: string, ...at: number[]) => box.dispatchEvent(Object.assign(new Event(type), { touches: at.map((clientY) => ({ clientY })) }));
    touch("touchstart", 300);
    touch("touchmove", 280);
    expect(scrolled).toBe(20);
    touch("touchstart", 280, 100);
    touch("touchmove", 200, 180);
    touch("touchmove", 150);
    expect(scrolled).toBe(20);
    touch("touchmove", 140);
    expect(scrolled).toBe(30);
    touch("touchmove", 120, 90);
    touch("touchmove", 60);
    expect(scrolled).toBe(30);
  });

  it("leaves the cards under the text, and cards whose text has not loaded, to the browser", async () => {
    await opened(600);
    toggle("n3").focus();
    await nextTick();
    expect([scrolled, one(LIST).style.transform]).toEqual([0, ""]);
    unmountEach();
    await opened(1000, { scroller: null });
    await focus("n3");
    expect([scrolled, shift()]).toEqual([0, 0]);
  });

  it("puts the cards level again once focus lands outside them, after the focused button was disabled and removed", async () => {
    ends = 100;
    const { rows } = await opened();
    await focus("n3");
    expect(shift()).toBe(-224);
    const button = toggle("n3") as HTMLButtonElement;
    button.disabled = true;
    button.blur();
    rows.value = rows.value.slice(0, 2);
    await settle();
    expect([button.isConnected, document.activeElement, shift()]).toEqual([false, document.body, -224]);
    const outside = document.body.appendChild(document.createElement("button"));
    outside.focus();
    await settle();
    expect(shift()).toBe(-100);
  });

  it("puts the cards level again on a press outside their column that takes no focus, not on one within it", async () => {
    ends = 100;
    await opened();
    await focus("n3");
    toggle("n3").blur();
    const press = async (target: HTMLElement) => {
      target.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
      window.dispatchEvent(new MouseEvent("mouseup"));
      await settle();
      return shift();
    };
    expect([await press(one("[data-card-group]")), await press(one("[data-cards-head]"))]).toEqual([-224, -224]);
    expect(await press(one("[data-text]"))).toBe(-100);
  });

  it("hands what is left to the text once it can scroll further, and leaves a text alone when nothing is left", async () => {
    ends = 100;
    const { rows } = await opened();
    await focus("n3");
    ends = END;
    rows.value = [...rows.value, row("n4", 60)];
    await settle();
    expect([scrolled, shift()]).toEqual([224, -224]);
    const moved = vi.fn();
    Object.defineProperty(scroller, "scrollTop", { configurable: true, get: () => scrolled, set: moved });
    rows.value = rows.value.slice(0, 3);
    await settle();
    expect([moved.mock.calls, shift()]).toEqual([[], -224]);
  });

  async function scrollBox(by: number): Promise<HTMLElement> {
    const box = one(LIST).parentElement!;
    box.scrollTop = by;
    box.dispatchEvent(new Event("scroll"));
    await settle();
    return box;
  }

  it("hands a scroll the browser gives the wide cards' box to the text, and to the cards alone past the text's end", async () => {
    ends = 100;
    await opened();
    expect([(await scrollBox(70)).scrollTop, scrolled, shift()]).toEqual([0, 70, -70]);
    expect([(await scrollBox(0)).scrollTop, scrolled, shift()]).toEqual([0, 70, -70]);
    expect([(await scrollBox(80)).scrollTop, scrolled, shift()]).toEqual([0, 100, -150]);
    await scrollText(100);
    expect(shift()).toBe(-150);
    await scrollText(90);
    expect(shift()).toBe(-90);
  });

  it("lets the cards under the text scroll by themselves, and starts them level when they are beside it again", async () => {
    await opened(600);
    expect([(await scrollBox(70)).scrollTop, scrolled]).toEqual([70, 0]);
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
    expect([one(LIST).parentElement!.scrollTop, scrolled, shift()]).toEqual([0, 0, 0]);
  });
});
