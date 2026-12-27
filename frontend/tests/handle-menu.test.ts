import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";

import HandleMenu from "@/shell/HandleMenu.vue";

import { escape, MENU, offered, pick, pressAt, pressHandle } from "./handle-press";
import { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";

const run = vi.fn();
const moved = vi.fn();
const shown = ref(true);
const Host = defineComponent({
  setup() {
    const menu = ref<InstanceType<typeof HandleMenu> | null>(null);
    return () => [
      h("h1", { tabindex: -1, "data-screen-heading": "" }, "Screen"),
      h("button", { type: "button", id: "beside" }, "Beside"),
      shown.value &&
        h("div", { id: "handle", role: "separator", tabindex: 0, "aria-label": "Resize it", onPointerdown: (event: PointerEvent) => menu.value!.press(event), onPointermove: moved, onMousemove: moved }, [
          h(HandleMenu, { ref: menu, items: [{ label: "One", run }, { label: "Two", run: () => (shown.value = false) }] }),
        ]),
    ];
  },
});

const handle = () => document.getElementById("handle")!;
const item = (name: string) => [...document.querySelectorAll<HTMLElement>(`${MENU} button`)].find((found) => found.textContent!.trim() === name)!;
const later = () => new Promise((done) => setTimeout(done, 10));

describe("the menu of a pane's handle", () => {
  let wrapper: { unmount(): void };
  let now: number;

  beforeEach(() => {
    stubResizeObserver();
    now = 10_000;
    vi.spyOn(performance, "now").mockImplementation(() => now);
    shown.value = true;
    wrapper = mount(Host, { attachTo: document.body });
  });
  afterEach(() => {
    wrapper.unmount();
    document.body.innerHTML = "";
    vi.clearAllMocks();
    vi.restoreAllMocks();
  });

  it.each(["mouse", "touch", "pen"])("a press and release without a drag opens the menu, by %s", async (pointerType) => {
    expect(offered()).toEqual([]);
    await pressHandle(handle(), [500], { pointerType });
    expect(offered()).toEqual(["One", "Two"]);
    expect(document.querySelector(MENU)!.getAttribute("aria-label")).toBe("Resize it, actions");
    expect(document.activeElement).toBe(item("One"));
  });

  it("a press that slips by 3px opens it, and nothing has moved", async () => {
    await pressAt(handle(), "pointerdown", 500);
    await pressAt(handle(), "pointermove", 503);
    handle().dispatchEvent(new MouseEvent("mousemove", { clientX: 503, bubbles: true }));
    expect(moved).not.toHaveBeenCalled();
    await pressAt(handle(), "pointerup", 503);
    expect(offered()).toEqual(["One", "Two"]);
  });

  it.each([
    ["of more than 3px", [500, 504]],
    ["back to where it began", [500, 540, 501]],
  ])("a drag %s opens nothing", async (_, path) => {
    await pressHandle(handle(), path);
    expect(moved).toHaveBeenCalledTimes(path.length - 1);
    expect(offered()).toEqual([]);
  });

  it("a release far from the press opens nothing, though no move told of it", async () => {
    await pressAt(handle(), "pointerdown", 500);
    await pressAt(handle(), "pointerup", 540);
    expect(offered()).toEqual([]);
  });

  it("a cancelled press, another button's and a release with no press open nothing", async () => {
    await pressAt(handle(), "pointerdown", 500);
    await pressAt(handle(), "pointercancel", 500);
    await pressAt(handle(), "pointerup", 500);
    expect(offered()).toEqual([]);
    await pressHandle(handle(), [500], { button: 2, buttons: 2 });
    expect(offered()).toEqual([]);
  });

  it("an action runs once, and the handle has the focus", async () => {
    await pressHandle(handle());
    await pick("One");
    expect(run).toHaveBeenCalledTimes(1);
    expect([offered(), document.activeElement]).toEqual([[], handle()]);
  });

  it("Esc closes it and the handle has the focus", async () => {
    await pressHandle(handle());
    await escape();
    await later();
    expect([offered(), document.activeElement]).toEqual([[], handle()]);
    await pressHandle(handle());
    expect(offered()).toEqual(["One", "Two"]);
  });

  it("a press elsewhere closes it and leaves the focus there", async () => {
    await pressHandle(handle());
    await later();
    now += 2_000;
    const beside = document.getElementById("beside")!;
    await pressAt(beside, "pointerdown", 300);
    beside.focus();
    await later();
    expect([offered(), document.activeElement]).toEqual([[], beside]);
  });

  it("a later press on the handle closes it, and the next opens it again", async () => {
    await pressHandle(handle());
    now += 2_000;
    await pressHandle(handle());
    expect([offered(), document.activeElement]).toEqual([[], handle()]);
    now += 2_000;
    await pressHandle(handle());
    expect(offered()).toEqual(["One", "Two"]);
  });

  it("the second press of a double-click neither closes it nor presses what came under the pointer", async () => {
    await pressHandle(handle());
    now += 200;
    await pressHandle(handle());
    expect(offered()).toEqual(["One", "Two"]);
    const click = () => new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 });
    await pressAt(item("One"), "pointerdown", 505);
    await pressAt(item("One"), "pointerup", 505);
    item("One").dispatchEvent(click());
    expect(run).not.toHaveBeenCalled();
    now += 1_000;
    await pressAt(item("One"), "pointerdown", 505);
    item("One").dispatchEvent(click());
    expect(run).toHaveBeenCalledTimes(1);
  });

  it("what a touch makes up afterwards presses nothing in it", async () => {
    await pressHandle(handle(), [500], { pointerType: "touch" });
    for (const type of ["touchstart", "mousedown", "click"]) {
      const made = new MouseEvent(type, { bubbles: true, cancelable: true, detail: 1 });
      item("One").dispatchEvent(made);
      expect(made.defaultPrevented).toBe(true);
    }
    expect(run).not.toHaveBeenCalled();
  });

  it("a drag that starts while it is open closes it", async () => {
    await pressHandle(handle());
    now += 200;
    await pressHandle(handle(), [500, 540]);
    await later();
    expect([offered(), document.activeElement]).toEqual([[], handle()]);
  });

  it("a drag begun soon after a click moves the pane, and closes the menu", async () => {
    const pressed = vi.fn();
    handle().addEventListener("pointerdown", pressed);
    document.addEventListener("pointerdown", pressed);
    await pressHandle(handle());
    pressed.mockClear();
    now += 200;
    await pressAt(handle(), "pointerdown", 500);
    expect(pressed).toHaveBeenCalledTimes(2);
    moved.mockClear();
    await pressAt(handle(), "pointermove", 540);
    expect(moved).toHaveBeenCalled();
    await pressAt(handle(), "pointerup", 540);
    await later();
    expect(offered()).toEqual([]);
    document.removeEventListener("pointerdown", pressed);
  });

  it("a click told of long after the press, as an assistive tool makes one, runs the action", async () => {
    await pressHandle(handle());
    now += 1_500;
    item("One").dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
    expect(run).toHaveBeenCalledTimes(1);
  });

  it("a window of another size closes it, with the focus on the handle", async () => {
    window.dispatchEvent(new Event("resize"));
    expect(document.activeElement).toBe(document.body);
    await pressHandle(handle());
    window.dispatchEvent(new Event("resize"));
    await settle();
    expect([offered(), document.activeElement]).toEqual([[], handle()]);
  });

  it.each([
    ["the menu open", async () => (shown.value = false)],
    ["the focus on it", async () => (await escape(), (shown.value = false))],
    ["its own action", () => pick("Two")],
  ])("a handle that goes away with %s leaves the focus on the screen's heading", async (_, go) => {
    await pressHandle(handle());
    await go();
    await settle();
    await later();
    expect(document.querySelector(MENU)).toBeNull();
    expect(document.activeElement).toBe(document.querySelector("h1"));
  });

  it("a handle that goes away on a page with no heading leaves the focus on the page", async () => {
    await pressHandle(handle());
    document.querySelector("h1")!.removeAttribute("data-screen-heading");
    shown.value = false;
    await settle();
    await later();
    expect(document.activeElement).toBe(document.body);
  });

  it("a handle that goes away leaves the focus alone where it is elsewhere", async () => {
    await pressHandle(handle());
    await escape();
    document.getElementById("beside")!.focus();
    shown.value = false;
    await settle();
    await later();
    expect(document.activeElement).toBe(document.getElementById("beside"));
  });
});
