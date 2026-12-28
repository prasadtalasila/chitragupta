import { afterEach, describe, expect, it, vi } from "vitest";

import { cited, type Drawn, drawn, KNOWN, mouse } from "./cited-grid";
import { OVERVIEW, SYNC } from "./corpus-data";

const TEXT = `Twins drift [@${SYNC};@${OVERVIEW}]. The end.`;
const PLACES = cited(TEXT, [`@${SYNC}`, SYNC, "one"], [`@${OVERVIEW}`, OVERVIEW, "two"]);

function read(wrap?: number) {
  const page = drawn(TEXT, "markdown", wrap);
  const handlers = { point: vi.fn(), leave: vi.fn(), open: vi.fn(), typed: vi.fn() };
  page.made.cite(PLACES, KNOWN);
  page.made.onCite(handlers);
  return { page, handlers };
}

const move = (page: Drawn, text: string, into = 0, more: MouseEventInit = {}) => mouse(page.view, "mousemove", page.on(text, into), more);
const selection = (page: Drawn) => [page.view.state.selection.main.anchor, page.view.state.selection.main.head];

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("the pointer on a citekey in Edit view", () => {
  it("answers only on the key's own characters, with their rectangle", () => {
    const { page } = read();
    const left = (TEXT.indexOf("@") - 1) * 10;
    expect(page.made.citedAt(left + 9, 10)).toBeNull();
    expect(page.made.citedAt(left + 11, 10)?.rect).toMatchObject({ x: left + 10, y: 0, width: (SYNC.length + 1) * 10, height: 20 });
    expect(page.made.citedAt(left + 11, 25)).toBeNull();
  });

  it("gives the rectangle of the visual line under the pointer of a key wrapped over two", () => {
    const { page } = read(20);
    const first = page.made.citedAt(...page.on(`@${SYNC}`));
    const second = page.made.citedAt(...page.on(`@${SYNC}`, 10));
    expect([first?.card, second?.card]).toEqual(["one", "one"]);
    expect(first?.rect).toMatchObject({ x: 130, y: 0, width: 70 });
    expect(second?.rect).toMatchObject({ x: 0, y: 20, width: (SYNC.length + 1 - 7) * 10 });
    expect(page.made.citedAt(125, 10)).toBeNull();
  });

  it("joins the pieces a key is drawn in on one line", () => {
    const { page } = read();
    const pieces = [new DOMRect(130, 0, 50, 20), new DOMRect(180, 2, 60, 16), new DOMRect(0, 30, 20, 20)];
    vi.spyOn(Range.prototype, "getClientRects").mockReturnValue(pieces as unknown as DOMRectList);
    expect(page.made.citedAt(185, 10)?.rect).toMatchObject({ x: 130, y: 0, width: 110, height: 20 });
  });

  it("points once on entering a key and leaves once on leaving it or the editor", () => {
    const { page, handlers } = read();
    move(page, "Twins");
    expect(handlers.leave).not.toHaveBeenCalled();
    move(page, `@${SYNC}`);
    move(page, `@${SYNC}`, 5);
    expect(handlers.point).toHaveBeenCalledOnce();
    expect(handlers.point).toHaveBeenCalledWith({ citekey: SYNC, card: "one", rect: expect.any(DOMRect) });
    move(page, `@${OVERVIEW}`);
    expect([handlers.point.mock.calls.length, handlers.leave.mock.calls.length]).toEqual([2, 1]);
    mouse(page.view, "mouseleave", [0, 0]);
    mouse(page.view, "mouseleave", [0, 0]);
    expect(handlers.leave).toHaveBeenCalledTimes(2);
  });

  it("keeps a tapped key when the mouse, which has not moved, is told of again, and leaves it once the mouse moves", () => {
    const { page, handlers } = read();
    const at = { screenX: 7001, screenY: 7 };
    move(page, "Twins", 0, at);
    const finger = Object.assign(new MouseEvent("pointerdown", { bubbles: true }), { pointerType: "touch" });
    page.view.contentDOM.dispatchEvent(finger);
    page.view.contentDOM.dispatchEvent(Object.assign(new MouseEvent("mousemove", { bubbles: true, cancelable: true, clientX: page.on(`@${SYNC}`)[0], clientY: page.on(`@${SYNC}`)[1] })));
    expect(handlers.point).toHaveBeenCalledOnce();
    mouse(page.view, "mouseleave", [0, 0], at);
    move(page, "Twins", 0, at);
    expect(handlers.leave).not.toHaveBeenCalled();
    move(page, "Twins", 0, { ...at, screenX: 7002 });
    expect(handlers.leave).toHaveBeenCalledOnce();
  });

  it("is still on the same key after text is typed above it", () => {
    const { page, handlers } = read();
    move(page, `@${SYNC}`);
    page.insert(0, "New. ");
    move(page, `@${SYNC}`);
    expect([handlers.point.mock.calls.length, handlers.leave.mock.calls.length, handlers.typed.mock.calls.length]).toEqual([1, 0, 1]);
  });

  it("never points while a button is held, and points after it is let go", () => {
    const { page, handlers } = read();
    move(page, `@${SYNC}`, 0, { buttons: 1 });
    expect(handlers.point).not.toHaveBeenCalled();
    move(page, `@${SYNC}`);
    move(page, `@${OVERVIEW}`, 0, { buttons: 1 });
    expect([handlers.point.mock.calls.length, handlers.leave.mock.calls.length]).toEqual([1, 1]);
    move(page, `@${OVERVIEW}`);
    expect(handlers.point).toHaveBeenLastCalledWith(expect.objectContaining({ card: "two" }));
  });

  it("opens on Shift+mousedown, leaving the selection and the focus as they were", () => {
    const { page, handlers } = read();
    page.view.dispatch({ selection: { anchor: 2, head: 4 } });
    const event = mouse(page.view, "mousedown", page.on(`@${SYNC}`), { shiftKey: true });
    expect(event.defaultPrevented).toBe(true);
    expect(handlers.open).toHaveBeenCalledExactlyOnceWith({ citekey: SYNC, card: "one", rect: expect.any(DOMRect) });
    expect(selection(page)).toEqual([2, 4]);
    expect(page.view.hasFocus).toBe(false);
    page.insert(TEXT.indexOf("@") + 1, "x");
    page.remove(TEXT.indexOf("@") + 1, TEXT.indexOf("@") + 2);
    page.insert(0, `See @${OVERVIEW}. `);
    mouse(page.view, "mousedown", page.on(`@${OVERVIEW}`), { shiftKey: true });
    expect(handlers.open).toHaveBeenLastCalledWith(expect.objectContaining({ citekey: OVERVIEW, card: null }));
  });

  it("extends the selection by Shift elsewhere, and calls nothing for a plain or a right click", () => {
    const { page, handlers } = read();
    page.view.dispatch({ selection: { anchor: 2 } });
    vi.spyOn(page.view, "posAndSideAtCoords").mockImplementation((({ x }: { x: number }) => ({ pos: Math.floor(x / 10), assoc: 1 })) as never);
    mouse(page.view, "mousedown", page.on("The end"), { shiftKey: true, detail: 1 });
    mouse(page.view, "mouseup", page.on("The end"));
    expect(selection(page)).toEqual([2, TEXT.indexOf("The end")]);
    mouse(page.view, "mousedown", page.on(`@${SYNC}`), { button: 2, shiftKey: true });
    mouse(page.view, "mousedown", page.on(`@${SYNC}`), { detail: 1 });
    mouse(page.view, "mouseup", page.on(`@${SYNC}`));
    expect(selection(page)).toEqual([TEXT.indexOf("@"), TEXT.indexOf("@")]);
    expect(handlers.open).not.toHaveBeenCalled();
  });

  it("does nothing while nobody listens", () => {
    const page = drawn(TEXT);
    page.made.cite(PLACES, KNOWN);
    move(page, `@${SYNC}`);
    mouse(page.view, "mouseleave", [0, 0]);
    page.insert(0, "New. ");
    expect(mouse(page.view, "mousedown", page.on(`@${SYNC}`), { shiftKey: true, button: 2 }).defaultPrevented).toBe(false);
  });

  it("places 500 keys in well under a frame's worth of time", () => {
    const text = Array.from({ length: 500 }, (_, index) => `Sentence ${index} cites a paper [@${SYNC}].`).join("\n\n");
    const page = drawn(text);
    const places = cited(text, ...Array.from({ length: 500 }, (_, index): [string, string, string] => [`@${SYNC}`, SYNC, `c${index}`]));
    const started = performance.now();
    page.made.cite(places, KNOWN);
    page.insert(0, "New. ");
    expect(performance.now() - started).toBeLessThan(50);
    expect(page.made.citedAt(...page.on("Sentence 3 cites a paper [@", 26))?.card).toBe("c3");
  });
});
