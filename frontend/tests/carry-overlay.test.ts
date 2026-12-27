import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import type { SectionEntry } from "@/api/generated/draft/dossier/sections";
import ReadOverlay from "@/carry/ReadOverlay.vue";

import { settle } from "./agent-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

function section(title: string, level: number, start: number, end: number): SectionEntry {
  return { title, level, start, end, lines: end - start + 1 };
}

const SECTIONS = [section("Title", 1, 1, 2), section("One", 2, 3, 6), section("Two", 2, 7, 7)];
const HTML = '<h1 data-line="1">Title</h1><h2 data-line="3">One</h2><p data-line="5">Para.</p><h2 data-line="7"><em>Two</em></h2>';

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubResizeObserver();
});
afterEach(unmountAll);

function pane(html = HTML): HTMLElement {
  const holder = document.createElement("div");
  const root = document.createElement("div");
  root.innerHTML = html;
  holder.append(root);
  document.body.append(holder);
  return root;
}

async function overlay(fields: Record<string, unknown> = {}) {
  const props = reactive({ root: pane(), sections: SECTIONS as readonly SectionEntry[], blocked: null as string | null, moveBlocked: null as string | null, chip: null as number | null, narrow: false, chosen: null as number | null, ...fields });
  const carry = vi.fn();
  const mounted = await mountWithApp({ setup: () => () => h(ReadOverlay, { ...props, onCarry: carry }) });
  return { props, carry, ...mounted };
}

function block(props: { root: HTMLElement }, line: number): HTMLElement {
  return props.root.querySelector<HTMLElement>(`[data-line="${line}"]`)!;
}

function trigger(): HTMLButtonElement | null {
  return document.querySelector("[data-heading-carry] button");
}

async function over(target: Element, name = "mouseover"): Promise<void> {
  target.dispatchEvent(new Event(name, { bubbles: true }));
  await settle();
}

function key(target: Element, name: string, shiftKey = false): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { key: name, shiftKey, bubbles: true, cancelable: true });
  target.dispatchEvent(event);
  return event;
}

describe("a section's carry button beside the Read pane", () => {
  it("shows beside a hovered or tapped heading, never the draft's title, and keeps its place over other blocks", async () => {
    const { props } = await overlay();
    expect(trigger()).toBeNull();
    await over(block(props, 1));
    expect(trigger()).toBeNull();
    await over(block(props, 3));
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “One”");
    expect(document.querySelector<HTMLElement>("[data-heading-carry]")!.style.top).toBe("0px");
    await over(block(props, 5).firstChild!.parentElement!);
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “One”");
    await over(block(props, 7).querySelector("em")!, "click");
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “Two”");
    expect(props.root.querySelector("[data-heading-carry]")).toBeNull();
    props.sections = [section("Title", 1, 1, 1)];
    await settle();
    expect(trigger()).toBeNull();
  });

  it("follows the focused heading and is the next Tab stop after it, Shift+Tab going back", async () => {
    const { props } = await overlay();
    const heading = block(props, 7);
    heading.tabIndex = 0;
    heading.focus();
    await over(heading, "focusin");
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “Two”");
    expect(key(heading, "ArrowDown").defaultPrevented).toBe(false);
    expect(key(heading, "Tab", true).defaultPrevented).toBe(false);
    expect(key(heading, "Tab").defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(trigger());
    expect(key(trigger()!, "Tab").defaultPrevented).toBe(false);
    expect(key(trigger()!, "Tab", true).defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(heading);
    await over(block(props, 5), "focusin");
    expect(trigger()).toBeNull();
    expect(key(block(props, 5), "Tab").defaultPrevented).toBe(false);
  });

  it("does not take Shift+Tab when it is shown for a hovered heading", async () => {
    const { props } = await overlay();
    await over(block(props, 3));
    expect(key(trigger()!, "Tab", true).defaultPrevented).toBe(false);
  });

  it("offers Copy and Move from its menu, and says why either is disabled", async () => {
    const { props, carry } = await overlay();
    await over(block(props, 3));
    trigger()!.click();
    await settle();
    expect([...document.querySelectorAll("[data-heading-menu] button")].map((found) => found.textContent)).toEqual(["Copy section to another draft…", "Move section to another draft…"]);
    document.querySelector<HTMLButtonElement>("[data-heading-menu] [data-carry-move]")!.click();
    await settle();
    expect(carry.mock.calls).toEqual([[{ kind: "section", value: "One" }, true]]);
    expect(document.querySelector("[data-heading-menu]")).toBeNull();
    props.moveBlocked = "The agent is writing this draft. Stop its turn or wait.";
    trigger()!.click();
    await settle();
    expect(document.querySelector<HTMLButtonElement>("[data-heading-menu] [data-carry-move]")!.disabled).toBe(true);
    expect(document.querySelector("[data-heading-menu] p")!.textContent).toBe("Move: The agent is writing this draft. Stop its turn or wait.");
    document.querySelector<HTMLButtonElement>("[data-heading-menu] [data-carry-copy]")!.click();
    await settle();
    expect(carry.mock.calls[1]).toEqual([{ kind: "section", value: "One" }, false]);
    props.blocked = "Save first: the editor has unsaved changes.";
    trigger()!.click();
    await settle();
    expect([...document.querySelectorAll<HTMLButtonElement>("[data-heading-menu] button")].map((found) => found.disabled)).toEqual([true, true]);
    expect(document.querySelector("[data-heading-menu] p")!.textContent).toBe("Save first: the editor has unsaved changes.");
  });

  it("keeps the first heading in view on the narrow tier, and marks the carried block until it is told otherwise", async () => {
    const tops: Record<string, number> = { "1": -40, "3": -10, "5": 20, "7": 60 };
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      const top = tops[this.dataset.line ?? ""] ?? 0;
      return { top, bottom: top + 20 } as DOMRect;
    });
    const { props } = await overlay({ narrow: true, chip: 4 });
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “One”");
    expect(document.querySelector<HTMLElement>("[data-carried-chip]")!.style.top).toBe("20px");
    tops["3"] = -30;
    props.root.dispatchEvent(new Event("scroll"));
    await settle();
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “Two”");
    props.chip = 9;
    await settle();
    expect(document.querySelector("[data-carried-chip]")).toBeNull();
    tops["7"] = -30;
    observer.resize(props.root, 300);
    await settle();
    expect(trigger()).toBeNull();
  });

  it("on the narrow tier stands only by the chosen block, and the carried mark gives its place to that block's button", async () => {
    const { props } = await overlay({ narrow: true, chip: 5, chosen: 5 });
    expect(trigger()).toBeNull();
    expect(document.querySelector("[data-carried-chip]")).toBeNull();
    props.chosen = 7;
    await settle();
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “Two”");
    expect(document.querySelector("[data-carried-chip]")).not.toBeNull();
    props.narrow = false;
    props.chosen = 5;
    await settle();
    expect(trigger()).toBeNull();
    await over(block(props, 3));
    expect(trigger()?.getAttribute("aria-label")).toBe("Carry the section “One”");
  });

  it("moves its listeners to a new pane, and leaves none behind", async () => {
    const { props, wrapper } = await overlay();
    const old = props.root;
    props.root = pane('<h2 data-line="1">One</h2>');
    props.sections = [section("One", 2, 1, 1)];
    await settle();
    await over(old.querySelector("h2")!);
    expect(trigger()).toBeNull();
    await over(props.root.querySelector("h2")!);
    expect(trigger()).not.toBeNull();
    const removed = vi.spyOn(props.root, "removeEventListener");
    wrapper.unmount();
    expect(removed).toHaveBeenCalledTimes(5);
  });

  it("carries a section whose title the draft repeats by its lines", async () => {
    const { props, carry } = await overlay({ sections: [section("Title", 1, 1, 2), section("One", 2, 3, 6), section("One", 2, 7, 7)] });
    await over(block(props, 7));
    trigger()!.click();
    await settle();
    document.querySelector<HTMLButtonElement>("[data-heading-menu] [data-carry-copy]")!.click();
    await settle();
    expect(carry.mock.calls).toEqual([[{ kind: "blocks", value: "7-7" }, false]]);
  });
});
