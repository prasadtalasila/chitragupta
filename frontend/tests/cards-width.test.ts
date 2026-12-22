import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { cardsKey, readCards } from "@/cards/state";
import type { View } from "@/cards/types";
import { fittedWidth } from "@/cards/width";

import { click, kind, notes, one, panel, unmountEach } from "./cards-data";
import { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";

const HANDLE = "[data-cards-handle]";
const shownWidth = () => one("[data-cards]").style.width;
const kept = (view: View) => readCards(localStorage, view).width;

describe("the cards panel's width", () => {
  let observer: ReturnType<typeof stubResizeObserver>;
  let capture: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    observer = stubResizeObserver();
    capture = vi.fn();
    HTMLElement.prototype.setPointerCapture = capture as never;
  });

  afterEach(() => {
    unmountEach();
    document.body.innerHTML = "";
    localStorage.clear();
    delete (HTMLElement.prototype as Partial<HTMLElement>).setPointerCapture;
  });

  async function wide(total: number): Promise<void> {
    observer.resize(one("[data-text]").parentElement!, total);
    await settle();
  }

  async function opened(total = 1440, view: View = "edit") {
    const found = panel([kind("Notes", notes())], view);
    await settle();
    await wide(total);
    return found;
  }

  async function fire(event: Event): Promise<Event> {
    one(HANDLE).dispatchEvent(event);
    await settle();
    return event;
  }
  const pointer = (type: string, clientX: number, init: PointerEventInit = {}) => fire(new PointerEvent(type, { clientX, pointerId: 7, bubbles: true, ...init }));
  const key = (name: string, init: KeyboardEventInit = {}) => fire(new KeyboardEvent("keydown", { key: name, bubbles: true, cancelable: true, ...init }));

  async function drag(from: number, to: number): Promise<void> {
    await pointer("pointerdown", from);
    await pointer("pointermove", to);
    await pointer("pointerup", to);
  }

  it.each([
    [320, 1440, 320],
    [600, 1440, 600],
    [900, 1000, 680],
    [100, 1440, 320],
    [600, 640, 320],
    [900, 1000.6, 680],
  ])("fits %d in %d as %d", (chosen, total, shown) => expect(fittedWidth(chosen, total)).toBe(shown));

  it.each([["missing", undefined], ["negative", -600], ["not a number", "600"], ["null", null]])("reads a stored width that is %s as 320, keeping the other values", (_, width) => {
    localStorage.setItem(cardsKey("edit"), JSON.stringify({ hidden: true, off: ["Style"], filter: { Notes: ["bad"] }, width }));
    expect(readCards(localStorage, "edit")).toEqual({ hidden: true, off: ["Style"], filter: { Notes: ["bad"] }, width: 320 });
  });

  it("opens at 320, widens under a drag to the left, and keeps the width for that view only", async () => {
    await opened();
    expect(shownWidth()).toBe("320px");
    await drag(1000, 720);
    expect(shownWidth()).toBe("600px");
    expect([kept("edit"), kept("read"), localStorage.getItem(cardsKey("read"))]).toEqual([600, 320, null]);
    expect(capture).toHaveBeenCalledWith(7);
    unmountEach();
    await opened();
    expect(shownWidth()).toBe("600px");
  });

  it("follows the pointer only between a press of the main button and its end, and stops at both minimums", async () => {
    await opened(1000);
    await pointer("pointermove", 500);
    await pointer("pointerdown", 600, { button: 2 });
    await pointer("pointermove", 500);
    expect(shownWidth()).toBe("320px");
    await pointer("pointerdown", 600);
    await pointer("pointermove", 560);
    expect(shownWidth()).toBe("360px");
    await pointer("pointermove", 100);
    expect(shownWidth()).toBe("680px");
    await pointer("pointermove", 900);
    expect(shownWidth()).toBe("320px");
    await pointer("pointermove", 550);
    await pointer("pointercancel", 550);
    await pointer("pointermove", 500);
    expect(shownWidth()).toBe("370px");
  });

  it("shows less in a narrowed window without forgetting the chosen width", async () => {
    await opened();
    await drag(1000, 720);
    await wide(800);
    expect([shownWidth(), kept("edit")]).toEqual(["480px", 600]);
    await pointer("pointerdown", 400);
    await pointer("pointermove", 400);
    await pointer("pointerup", 400);
    await key("ArrowLeft");
    expect(kept("edit")).toBe(600);
    await wide(1440);
    expect(shownWidth()).toBe("600px");
  });

  it("goes back to 320 on a double-click, even where the window already shows no more", async () => {
    await opened();
    await drag(1000, 720);
    await wide(640);
    expect(shownWidth()).toBe("320px");
    await fire(new MouseEvent("dblclick", { bubbles: true }));
    expect(kept("edit")).toBe(320);
  });

  it("moves by the keys the other handles move by, and Enter hides the cards", async () => {
    await opened(1000);
    expect((await key("ArrowLeft")).defaultPrevented).toBe(true);
    expect(shownWidth()).toBe("340px");
    await key("ArrowRight");
    expect(shownWidth()).toBe("320px");
    await key("ArrowLeft", { shiftKey: true });
    expect(shownWidth()).toBe("680px");
    await key("End");
    expect(shownWidth()).toBe("320px");
    await key("Home");
    expect(shownWidth()).toBe("680px");
    expect((await key("Tab")).defaultPrevented).toBe(false);
    expect((await key("Enter")).defaultPrevented).toBe(true);
    expect([document.querySelector("[data-cards]"), document.activeElement]).toEqual([null, one("[data-cards-strip]")]);
  });

  it("names its handle after the view, tells its width, and leaves focus in the text when pressed", async () => {
    await opened(1000);
    const handle = one(HANDLE);
    expect(["role", "aria-orientation", "tabindex", "aria-label"].map((name) => handle.getAttribute(name))).toEqual(["separator", "vertical", "0", "Resize the cards panel in Edit view"]);
    expect(["aria-valuemin", "aria-valuenow", "aria-valuemax"].map((name) => handle.getAttribute(name))).toEqual(["320", "320", "680"]);
    expect((await fire(new MouseEvent("mousedown", { bubbles: true, cancelable: true }))).defaultPrevented).toBe(true);
    unmountEach();
    localStorage.setItem(cardsKey("read"), JSON.stringify({ hidden: false }));
    await opened(1000, "read");
    expect(one(HANDLE).getAttribute("aria-label")).toBe("Resize the cards panel in Read view");
  });

  it("has no handle where the cards are hidden, absent or under the text, whose list grows to half the view's height", async () => {
    await opened();
    await click("[data-cards-hide]");
    expect(document.querySelector(HANDLE)).toBeNull();
    await click("[data-cards-strip]");
    expect(document.querySelector(HANDLE)).not.toBeNull();
    await wide(639);
    expect([document.querySelector(HANDLE), shownWidth()]).toEqual([null, ""]);
    expect(one('[aria-label="Cards"]').parentElement!.className.split(" ")).toContain("max-h-[50vh]");
    unmountEach();
    panel([]);
    await settle();
    await wide(1440);
    expect(document.querySelector(HANDLE)).toBeNull();
  });

  it("never remounts the text, whatever the cards do", async () => {
    await opened();
    const text = one("[data-text]");
    await drag(1000, 720);
    await click("[data-cards-hide]");
    await click("[data-cards-strip]");
    await wide(600);
    await click("[data-cards-hide]");
    await wide(1440);
    await click("[data-cards-strip]");
    expect([one("[data-text]") === text, shownWidth()]).toEqual([true, "600px"]);
  });
});
