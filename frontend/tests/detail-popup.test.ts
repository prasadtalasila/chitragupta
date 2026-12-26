import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import DetailPopup from "@/panes/DetailPopup.vue";
import { useLayoutStore } from "@/stores/layout";

import { stubResizeObserver } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  setActivePinia(createPinia());
});
afterEach(() => (document.body.innerHTML = ""));

const TABLE = '<button id="row">Row</button><table data-view-focus tabindex="-1"></table>';

function popupWith({ open = false, behind = TABLE, outside = "" } = {}) {
  const pane = document.createElement("section");
  pane.dataset.pane = "view";
  document.body.innerHTML = outside;
  document.body.append(pane);
  const wrapper = mount(DetailPopup, { props: { open, label: "digital twin", choice: "topic digital twin" }, slots: { default: behind, details: '<button id="inside">Inside</button>' }, attachTo: pane });
  return { wrapper, closes: () => wrapper.emitted("close")?.length ?? 0 };
}

const at = (selector: string) => document.querySelector(selector) as HTMLElement;
const dialog = () => at('[role="dialog"]');
const body = () => at("[data-popup-body]");
const scrim = () => at("[data-popup-scrim]");
const esc = (target: HTMLElement) => target.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));

function press(target: HTMLElement, { x = 100, y = 100 } = {}): void {
  const over = { bubbles: true, cancelable: true, clientX: x, clientY: y, detail: 1 };
  target.dispatchEvent(new MouseEvent("pointerdown", over));
  const now = target.isConnected ? target : at("#row");
  for (const type of ["touchstart", "pointerup", "mousedown", "click"]) now.dispatchEvent(new MouseEvent(type, over));
}

function clock() {
  const spy = vi.spyOn(performance, "now").mockReturnValue(1_000);
  return (ms: number) => void spy.mockReturnValue(1_000 + ms);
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

  it("closes by its button, by Esc and by a press on the view behind, once each", () => {
    const { closes } = popupWith({ open: true });
    const heard = vi.fn();
    document.body.addEventListener("keydown", heard);
    at('[aria-label="Close"]').click();
    expect(closes()).toBe(1);
    esc(at("#inside"));
    expect(closes()).toBe(2);
    expect(heard).not.toHaveBeenCalled();
    document.body.removeEventListener("keydown", heard);
    press(scrim());
    expect(closes()).toBe(3);
  });

  it("stays open on the rest of the double press that opened it, and on the click a touch on the view makes up", async () => {
    const later = clock();
    const { wrapper, closes } = popupWith();
    press(at("#row"));
    await show(wrapper, true);
    later(400);
    press(scrim());
    expect(closes()).toBe(0);
    scrim().dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
    expect(closes()).toBe(0);
  });

  it("closes on a separate press however soon, and on one of a run of quick presses", async () => {
    const later = clock();
    const { wrapper, closes } = popupWith();
    press(at("#row"));
    await show(wrapper, true);
    later(100);
    press(scrim(), { x: 300 });
    expect(closes()).toBe(1);
    press(at("#row"));
    for (const ms of [300, 500, 700]) {
      later(ms);
      press(scrim());
    }
    expect(closes()).toBe(2);
  });

  it.each(['[aria-label="Close"]', "#inside"])("keeps the rest of the press that opened it from its own control %s, but not the keyboard", async (control) => {
    const later = clock();
    const { wrapper, closes } = popupWith();
    press(at("#row"));
    await show(wrapper, true);
    const heard = vi.fn();
    at(control).addEventListener("click", heard);
    at(control).dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
    later(250);
    press(at(control));
    expect([heard.mock.calls.length, closes()]).toEqual([0, 0]);
    at(control).click();
    expect(heard).toHaveBeenCalledTimes(1);
    later(501);
    press(at(control));
    expect(heard).toHaveBeenCalledTimes(2);
  });

  it("lets the same place be pressed again as soon as Esc has closed it", async () => {
    clock();
    const { wrapper } = popupWith();
    press(at("#row"));
    await show(wrapper, true);
    esc(body());
    await show(wrapper, false);
    const heard = vi.fn();
    at("#row").addEventListener("click", heard);
    press(at("#row"));
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it.each(["the view behind", "✕", "✕ over a paper read"])("keeps the rest of a double press on %s, which closed it, from the view", async (where) => {
    const later = clock();
    const { wrapper } = popupWith({ open: true });
    const heard = vi.fn();
    for (const type of ["pointerdown", "touchstart", "mousedown", "pointerup", "click"]) at("#row").addEventListener(type, heard);
    if (where === "✕ over a paper read") await wrapper.setProps({ reading: "sample_dt_factory_2022" });
    press(where === "the view behind" ? scrim() : at('[aria-label="Close"]'));
    await wrapper.setProps({ reading: null });
    await show(wrapper, false);
    for (const ms of [250, 500, 750]) {
      later(ms);
      press(at("#row"));
    }
    expect(heard).not.toHaveBeenCalled();
    at("#row").click();
    expect(heard).toHaveBeenCalledTimes(1);
    later(1_300);
    press(at("#row"));
    expect(heard).toHaveBeenCalledTimes(6);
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

  it("leaves the caret in the search bar, which a phone draws in the same pane", async () => {
    const { wrapper } = popupWith({ behind: '<input data-search-box>' });
    at("[data-search-box]").focus();
    await show(wrapper, true);
    expect(document.activeElement).toBe(at("[data-search-box]"));
  });

  it("takes the focus from a box in its own pane", async () => {
    const { wrapper } = popupWith({ behind: '<input id="find">' });
    at("#find").focus();
    await show(wrapper, true);
    expect(document.activeElement).toBe(body());
  });

  it("starts a new choice at its top, with the focus where the keys scroll it, also under the same name", async () => {
    const { wrapper } = popupWith({ open: true, outside: '<textarea id="prompt"></textarea>' });
    at("#inside").focus();
    body().scrollTop = 40;
    await wrapper.setProps({ choice: "topic of the same name" });
    expect([body().scrollTop, document.activeElement]).toEqual([0, body()]);
    body().scrollTop = 40;
    await wrapper.setProps({ label: "a name read later" });
    expect(body().scrollTop).toBe(40);
    at("#prompt").focus();
    await wrapper.setProps({ choice: "topic-0" });
    expect(document.activeElement).toBe(at("#prompt"));
    await show(wrapper, false);
    await wrapper.setProps({ choice: "" });
    expect(dialog()).toBeNull();
  });

  it("puts the focus on its body when a press inside lands on nothing that takes it", () => {
    popupWith({ open: true });
    expect(dialog().tabIndex).toBe(-1);
    expect(dialog().hasAttribute("tabindex")).toBe(true);
    dialog().focus();
    expect(document.activeElement).toBe(body());
  });

  it.each(["removed", "disabled"])("takes the focus back when the control that had it is %s", async (how) => {
    popupWith({ open: true, outside: '<textarea id="prompt"></textarea>' });
    await nextTick();
    at("#inside").focus();
    if (how === "removed") at("#inside").remove();
    else at("#inside").setAttribute("disabled", "");
    await vi.waitFor(() => expect(document.activeElement).toBe(body()));
    at("#prompt").focus();
    body().append("more");
    await new Promise((done) => setTimeout(done));
    expect(document.activeElement).toBe(at("#prompt"));
  });

  it("leaves the focus alone when a control goes that the person had moved it from", async () => {
    popupWith({ open: true, outside: '<textarea id="prompt"></textarea>' });
    await nextTick();
    for (const away of [() => at("#prompt").focus(), () => at("#inside").blur()]) {
      at("#inside").focus();
      away();
      await nextTick();
      (document.activeElement as HTMLElement).blur();
      at("#inside").setAttribute("disabled", "");
      await new Promise((done) => setTimeout(done));
      expect(document.activeElement).toBe(document.body);
      at("#inside").removeAttribute("disabled");
    }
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
