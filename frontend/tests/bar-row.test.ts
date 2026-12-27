import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { settle } from "./agent-dom";
import { bar, button, CHAPTER, form, mine, names, opened, press, select, sentTo, setUp, tearDown, text, world } from "./rewrite-dom";

const ORDER = ["Tighten", "Clarify", "Add citation", "Ask for…", "My actions ▾", "Copy to…", "Move to…", "Edit actions"];
const TOOL = 100;
const COUNTS = 200;
const GAP = 8;
const MORE = 44;

const row = () => document.querySelector<HTMLElement>("[data-bar-row]")!;
const items = () => [...document.querySelectorAll<HTMLElement>("[data-more-item]")].map(text);
const more = () => button(bar(), "More actions");
const widthFor = (tools: number) => tools * (TOOL + GAP) + MORE;
const ALL = ORDER.length * (TOOL + GAP) - GAP;
let width = Infinity;
let observer: Awaited<ReturnType<typeof opened>>["observer"];

function sizes(): void {
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockImplementation(function (this: HTMLElement) {
    if (this.hasAttribute("data-tool-id")) return TOOL;
    return this.hasAttribute("data-bar-spare") ? COUNTS : 0;
  });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(function (this: HTMLElement) {
    return this.hasAttribute("data-bar-row") ? width : 0;
  });
}

async function resize(to: number): Promise<void> {
  width = to;
  observer.resize(row(), to);
  await settle();
}

async function shown(room: number, props: Record<string, unknown> = {}) {
  width = room;
  const found = await opened("edit", props);
  observer = found.observer;
  await select("ends here");
  return found;
}

async function openMenu(): Promise<void> {
  more().click();
  await settle();
}

const choose = async (label: string) => {
  [...document.querySelectorAll<HTMLElement>("[data-more-item]")].find((found) => text(found) === label)!.click();
  await settle();
};

describe("the selection bar's one row", () => {
  beforeEach(() => {
    setUp();
    world.rows.push(mine("Numbers first"));
    sizes();
  });
  afterEach(() => {
    tearDown();
    vi.restoreAllMocks();
  });

  const counted = () => [...document.querySelectorAll("[data-rewrite-count], [data-selection-count]")].map((found) => found.classList.contains("sr-only"));

  it("holds every button in the order of use, with both counts where there is room for them", async () => {
    await shown(ALL + GAP + COUNTS);
    expect(names(row())).toEqual(ORDER);
    expect(counted()).toEqual([false, false]);
    await resize(ALL + GAP + COUNTS - 1);
    expect(names(row())).toEqual(ORDER);
    expect(counted()).toEqual([true, true]);
  });

  it("moves the buttons that have no room under ⋯, from the right, the rewrite actions above Copy and Move", async () => {
    await shown(widthFor(3));
    expect(names(row())).toEqual([...ORDER.slice(0, 3), "More actions"]);
    await openMenu();
    expect(items()).toEqual(["Ask for…", "My actions…", "Edit actions…", "Copy to…", "Move to…"]);
    const rule = document.querySelector("[data-more-item='edit'] ~ hr")!;
    expect(rule.previousElementSibling!.getAttribute("data-more-item")).toBe("edit");
    expect(document.querySelectorAll("hr")).toHaveLength(1);
    await choose("Copy to…");
    await vi.waitFor(() => expect(document.querySelector("[data-carry-dialog]")).not.toBeNull());
  });

  it("puts no rule in a menu of one kind", async () => {
    await shown(widthFor(7));
    await openMenu();
    expect(items()).toEqual(["Edit actions…"]);
    expect(document.querySelector("hr")).toBeNull();
  });

  it("does from the menu what the button does, its form over the bar", async () => {
    await shown(widthFor(1));
    await openMenu();
    await choose("Clarify");
    expect(sentTo("/api/agent/rewrite")).toMatchObject([{ action: "clarify" }]);
    await select("ends");
    await openMenu();
    await choose("Ask for…");
    expect(form()!.getAttribute("aria-label")).toBe("Ask for a rewrite");
    await press(form(), "Cancel");
    await openMenu();
    await choose("My actions…");
    expect(form()!.getAttribute("aria-label")).toBe("My actions");
  });

  it("gives the focus to ⋯ when the button that had it goes there", async () => {
    await shown(widthFor(8));
    button(row(), "Edit actions").focus();
    await resize(widthFor(3));
    expect(document.activeElement).toBe(more());
  });

  it("gives the focus to the last button when ⋯ goes, whether ⋯ or its open menu had it", async () => {
    await shown(widthFor(3));
    more().focus();
    await resize(widthFor(8));
    expect(document.activeElement).toBe(button(row(), "Edit actions"));
    await resize(widthFor(3));
    await openMenu();
    document.querySelector<HTMLElement>("[data-more-item]")!.focus();
    await resize(widthFor(8));
    expect(document.activeElement).toBe(button(row(), "Edit actions"));
  });

  it("gives a reason a line of its own, with Copy and Move below it", async () => {
    const { agent } = await shown(widthFor(3));
    agent.running = true;
    await settle();
    expect(names(row())).toEqual(["Copy to…", "Move to…"]);
    expect(row().contains(document.querySelector("[data-rewrite-blocked]"))).toBe(false);
  });

  it("holds the rewrite actions alone for a LaTeX draft", async () => {
    await shown(Infinity, { draft: CHAPTER });
    expect(names(row())).toEqual(["Tighten", "Clarify", "Add citation", "Ask for…", "My actions ▾", "Edit actions"]);
  });

  it("leaves a bar beside a selection in Read view whole, and as wide as it is", async () => {
    width = 10;
    await opened("read");
    document.getSelection()!.selectAllChildren(document.querySelector("[data-read] p")!);
    document.dispatchEvent(new Event("selectionchange"));
    await settle();
    expect(names(row())).toEqual(["Copy to…", "Move to…"]);
    expect(document.querySelector("[data-selection-count]")!.className).not.toContain("sr-only");
  });

  it("keeps the first click after a selection, though its buttons were being measured", async () => {
    await shown(widthFor(3));
    button(row(), "Tighten").dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 }));
    await settle();
    expect(sentTo("/api/agent/rewrite")).toHaveLength(1);
  });
});
