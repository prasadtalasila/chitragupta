import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { begin, chip, editing, end, fire, hover, keyButton, pass, preview, reading } from "./cite-preview-dom";
import { mouse } from "./cited-grid";
import { OVERVIEW, SYNC } from "./corpus-data";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));

beforeEach(begin);
afterEach(end);

const AT = { screenX: 5000, screenY: 40 };
const heading = () => document.querySelector("[data-read] h1")!;

describe("a citekey that comes under a still pointer in Read view", () => {
  it("is previewed only once the pointer moves on it", async () => {
    await reading();
    fire(heading(), "pointerover", AT);
    fire(heading(), "pointermove", AT);
    fire(chip(OVERVIEW), "pointerover", AT);
    fire(chip(OVERVIEW), "pointermove", AT);
    await pass(1000);
    expect(preview()).toBeNull();
    fire(chip(OVERVIEW), "pointermove", { ...AT, screenX: 5001 });
    await pass(350);
    expect(preview()?.getAttribute("aria-label")).toBe(`Evidence for ${OVERVIEW}`);
  });

  it("takes the preview away from the one that was there", async () => {
    await reading();
    fire(chip(OVERVIEW), "pointerover", AT);
    fire(chip(OVERVIEW), "pointermove", AT);
    fire(chip(SYNC), "pointerover", AT);
    await pass(1000);
    expect(preview()).toBeNull();
    fire(chip(SYNC), "pointermove", { ...AT, screenY: 41 });
    await pass(350);
    expect(preview()?.getAttribute("aria-label")).toBe(`Evidence for ${SYNC}`);
  });

  it("gives no preview back to a focused one as another is scrolled away", async () => {
    await reading();
    keyButton(OVERVIEW).focus();
    await pass(350);
    fire(chip(SYNC), "pointerover", AT);
    fire(chip(SYNC), "pointermove", AT);
    await pass(350);
    expect(preview()?.getAttribute("aria-label")).toBe(`Evidence for ${SYNC}`);
    fire(heading(), "pointerover", AT);
    await pass(1000);
    expect(preview()).toBeNull();
    await hover(OVERVIEW);
    expect(preview()?.getAttribute("aria-label")).toBe(`Evidence for ${OVERVIEW}`);
  });

  it("is previewed by the focus all the same", async () => {
    await reading();
    fire(heading(), "pointerover", AT);
    fire(chip(OVERVIEW), "pointerover", AT);
    keyButton(OVERVIEW).focus();
    await pass(350);
    expect(preview()).not.toBeNull();
  });

  it("is not taken for pointed at before the page has seen the pointer move", async () => {
    vi.resetModules();
    const { pointerMoved } = await import("@/document/pointer");
    fire(document.body, "pointerover", AT);
    expect(pointerMoved()).toBe(false);
    fire(document.body, "pointermove", { ...AT, screenX: 5001 });
    expect(pointerMoved()).toBe(true);
  });

  it("does not close the preview of a citekey the pointer has not left", async () => {
    await reading();
    await hover(OVERVIEW);
    fire(keyButton(OVERVIEW), "pointerover", AT);
    fire(chip(OVERVIEW), "pointerover", AT);
    await pass(1000);
    expect(preview()).not.toBeNull();
  });
});

describe("a citekey that comes under a still pointer in Edit view", () => {
  it("is previewed only once the pointer moves on it", async () => {
    const { edit } = await editing();
    mouse(edit.view, "mousemove", [5, 10], AT);
    edit.insert(0, "x");
    mouse(edit.view, "mousemove", edit.on(`@${OVERVIEW}`), AT);
    await pass(1000);
    expect(preview()).toBeNull();
    expect(edit.view.dom.hasAttribute("data-over-cite")).toBe(false);
    mouse(edit.view, "mousemove", edit.on(`@${OVERVIEW}`), { ...AT, screenX: 5001 });
    await pass(350);
    expect(preview()).not.toBeNull();
  });

  it("is let go by a scroll, and previewed again once the pointer moves on it", async () => {
    const { edit } = await editing();
    const scroll = () => edit.view.scrollDOM.dispatchEvent(new Event("scroll"));
    mouse(edit.view, "mousemove", edit.on(`@${OVERVIEW}`));
    scroll();
    await pass(1000);
    expect(preview()).toBeNull();
    mouse(edit.view, "mousemove", edit.on(`@${OVERVIEW}`));
    await pass(350);
    expect(preview()).not.toBeNull();
  });
});
