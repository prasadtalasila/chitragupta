import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, type PropType, ref, type Ref } from "vue";

import CardPanel from "@/cards/CardPanel.vue";
import { groupRows, linesOf } from "@/cards/groups";
import { cardsKey, readCards } from "@/cards/state";
import type { CardRow, CardType, View } from "@/cards/types";

import { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";

const Summary = defineComponent({
  props: { row: { type: Object as PropType<CardRow>, required: true } },
  setup: (props) => () => h("span", `${props.row.id} on ${props.row.line}`),
});
const Quick = defineComponent({
  props: { row: { type: Object as PropType<CardRow>, required: true } },
  emits: ["open"],
  setup: (props, { emit }) => () => h("button", { type: "button", "data-quick": props.row.id, onClick: () => emit("open") }, "Go"),
});
const Detail = defineComponent({
  props: { row: { type: Object as PropType<CardRow>, required: true } },
  setup: (props) => () => h("p", { "data-detail": props.row.id }, `all about ${props.row.id}`),
});

function kind(name: string, rows: Ref<CardRow[]>, views: View[] = ["edit", "read"]): CardType {
  return {
    name,
    tone: name === "Notes" ? "blue" : "orange",
    views,
    filters: [
      { key: "all", label: "All", test: () => true },
      { key: "bad", label: "Bad", test: (row) => row.worst > 1 },
    ],
    rows: () => rows.value,
    attrs: (row) => ({ "data-fake": row.id }),
    summary: Summary,
    quick: Quick,
    detail: Detail,
  };
}

const row = (id: string, line: number, worst = 1): CardRow => ({ id, line, worst });
const notes = () => ref([row("n1", 1), row("n2", 2, 3), row("n3", 10)]);
const marks = () => ref([row("m1", 20, 2)]);
const wrappers: { unmount(): void }[] = [];
const scroller = document.createElement("div");

function panel(types: CardType[], view: View = "edit") {
  const dots = vi.fn();
  const wrapper = mount(CardPanel, {
    props: { view, types, anchor: (found: CardRow) => ({ top: found.line * 20, at: found.line }), revision: 0, scroller, onDots: dots },
    slots: { default: () => h("div", { "data-text": "" }) },
    attachTo: document.body,
  });
  wrappers.push(wrapper);
  return { wrapper, dots };
}

const all = (selector: string) => [...document.querySelectorAll<HTMLElement>(selector)];
const one = (selector: string) => document.querySelector<HTMLElement>(selector)!;
const texts = (selector: string) => all(selector).map((found) => found.textContent!.trim().replace(/\s+/g, " "));
const rowIds = () => all("[data-card-row]").map((found) => found.getAttribute("data-fake"));

async function click(selector: string): Promise<void> {
  one(selector).click();
  await settle();
}

function key(code: string, altKey = true): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { code, key: "c", altKey, cancelable: true });
  window.dispatchEvent(event);
  return event;
}

describe("the card panel", () => {
  beforeEach(() => vi.stubGlobal("innerWidth", 1440));

  afterEach(() => {
    for (const wrapper of wrappers.splice(0)) wrapper.unmount();
    document.body.innerHTML = "";
    localStorage.clear();
  });

  it("puts a chip per type with its count, and hides a type's rows while its chip is off", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    expect(texts("[data-cards-head] > span")).toEqual(["Cards · 4"]);
    expect(texts("[data-type-chip]")).toEqual(["Notes 3", "Marks 1"]);
    await click('[data-type-chip="Notes"]');
    expect(one('[data-type-chip="Notes"]').getAttribute("aria-pressed")).toBe("false");
    expect(rowIds()).toEqual(["m1"]);
    expect(JSON.parse(localStorage.getItem(cardsKey("edit"))!).off).toEqual(["Notes"]);
    await click('[data-type-chip="Notes"]');
    expect(rowIds()).toEqual(["n2", "n1", "n3", "m1"]);
  });

  it("shows a type that is not for this view as a disabled chip, and nothing at all when no type has rows here", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks(), ["edit"])], "read");
    await settle();
    expect(texts("[data-type-chip]")).toEqual(["Notes 3", "Marks · Edit view only"]);
    expect((one('[data-type-chip="Marks"]') as HTMLButtonElement).disabled).toBe(true);
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
    for (const wrapper of wrappers.splice(0)) wrapper.unmount();
    panel([kind("Marks", marks(), ["edit"])], "read");
    await settle();
    expect(document.querySelector("[data-cards-head]")).toBeNull();
    expect(document.querySelector("[data-text]")).not.toBeNull();
  });

  it("lays out each type's filters inline on a wide window, and folds them under Filters below that", async () => {
    panel([kind("Notes", notes())]);
    await settle();
    expect(document.querySelector("[data-cards-filters-toggle]")).toBeNull();
    expect(texts("[data-cards-filters] [data-chip]")).toEqual(["All 3", "Bad 1"]);
    for (const wrapper of wrappers.splice(0)) wrapper.unmount();
    vi.stubGlobal("innerWidth", 1024);
    panel([kind("Notes", notes())]);
    await settle();
    expect(document.querySelector("[data-cards-filters]")).toBeNull();
    expect(texts("[data-cards-filters-toggle]")).toEqual(["Filters ▾"]);
    await click("[data-cards-filters-toggle]");
    await click('[data-chip="bad"]');
    expect(one('[data-chip="bad"]').getAttribute("aria-pressed")).toBe("true");
    expect(texts("[data-cards-filters-toggle]")).toEqual(["Filters ▾ (1 on)"]);
    expect(rowIds()).toEqual(["n2"]);
    await click("[data-cards-filters-toggle]");
    expect(document.querySelector("[data-cards-filters]")).toBeNull();
    vi.stubGlobal("innerWidth", 1500);
    window.dispatchEvent(new Event("resize"));
    await settle();
    expect(document.querySelector("[data-cards-filters-toggle]")).toBeNull();
    expect(document.querySelector("[data-cards-filters]")).not.toBeNull();
  });

  it("folds rows whose words are near into one card, worst first, each closed with its quick action until opened", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    expect(all("[data-card-group]").map((group) => group.querySelectorAll("[data-card-row]").length)).toEqual([2, 1, 1]);
    expect(texts("[data-card-group] > div")).toEqual(["Lines 1–2 · 2"]);
    expect(all("[data-detail]").map((found) => found.dataset.detail)).toEqual(["n3", "m1"]);
    expect(all("[data-quick]").map((found) => found.dataset.quick)).toEqual(["n2", "n1"]);
    await click('[data-fake="n1"] [data-row-toggle]');
    expect(one('[data-fake="n1"] [data-row-toggle]').getAttribute("aria-expanded")).toBe("true");
    await click('[data-quick="n2"]');
    expect(all("[data-detail]").map((found) => found.dataset.detail)).toEqual(["n2", "n1", "n3", "m1"]);
    await click('[data-fake="n1"] [data-row-toggle]');
    await click("[data-card-group] > div > button");
    expect(all("[data-quick]").map((found) => found.dataset.quick)).toEqual(["n2", "n1"]);
    await click('[data-fake="n3"] [data-row-toggle]');
    expect(all("[data-quick]").map((found) => found.dataset.quick)).toEqual(["n2", "n1", "n3"]);
  });

  it("names a group by its line, or as the whole draft when none of its rows has one", () => {
    const type = kind("Notes", ref([]));
    const at = (found: CardRow) => ({ row: found, type, anchor: { top: 0, at: found.id === "b" ? 1 : 2 } });
    const [group] = groupRows([at(row("a", 3)), at(row("b", 3))]);
    expect([group!.rows.map((found) => found.row.id), linesOf(group!)]).toEqual([["b", "a"], "Line 3"]);
    expect(linesOf(groupRows([at(row("a", 0)), at(row("b", 0))])[0]!)).toBe("Whole draft");
  });

  it("sets each card level with its words on a wide panel, pushing a card down below the one above, and follows the scroll", async () => {
    const observer = stubResizeObserver();
    const heights = vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(100);
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
    expect(document.querySelector("[data-cards][data-wide]")).not.toBeNull();
    expect(all("[data-card-group]").map((group) => group.style.top)).toEqual(["20px", "200px", "400px"]);
    heights.mockReturnValue(300);
    observer.resize(one("[data-card-group]"), 300);
    await settle();
    expect(all("[data-card-group]").map((group) => group.style.top)).toEqual(["20px", "328px", "636px"]);
    scroller.scrollTop = 40;
    scroller.dispatchEvent(new Event("scroll"));
    await settle();
    expect(one('[aria-label="Cards"]').style.transform).toBe("translateY(-40px)");
  });

  it("folds a wide panel to a strip with the counts, marks the lines with dots, and reopens from the strip or a dot", async () => {
    const observer = stubResizeObserver();
    const { dots } = panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    observer.resize(one("[data-text]").parentElement!, 1000);
    await settle();
    expect(texts("[data-cards-hide]")).toEqual(["Hide ▸"]);
    await click("[data-cards-hide]");
    expect(document.querySelector("[data-cards]")).toBeNull();
    expect(document.querySelector("[data-cards-head]")).toBeNull();
    expect([one("[data-cards-strip]").textContent, texts("[data-cards-strip] [data-count]")]).toEqual(["◂Cards · 431", ["3", "1"]]);
    expect(dots.mock.lastCall![0]).toEqual([
      { line: 1, tone: "blue" },
      { line: 2, tone: "blue" },
      { line: 10, tone: "blue" },
      { line: 20, tone: "orange" },
    ]);
    expect(JSON.parse(localStorage.getItem(cardsKey("edit"))!).hidden).toBe(true);
    await click("[data-cards-strip]");
    expect(document.querySelector("[data-cards]")).not.toBeNull();
    expect(dots.mock.lastCall![0]).toEqual([]);
    await click("[data-cards-hide]");
    dots.mock.lastCall![1]();
    await settle();
    expect(document.querySelector("[data-cards-strip]")).toBeNull();
  });

  it("hides and shows the panel on Alt+C, while it has rows", async () => {
    panel([kind("Notes", notes())]);
    await settle();
    expect(key("KeyC").defaultPrevented).toBe(true);
    await settle();
    expect(document.querySelector("[data-cards]")).toBeNull();
    expect(key("KeyX").defaultPrevented).toBe(false);
    key("KeyC");
    await settle();
    expect(document.querySelector("[data-cards]")).not.toBeNull();
    for (const wrapper of wrappers.splice(0)) wrapper.unmount();
    panel([kind("Notes", ref([]))]);
    expect(key("KeyC").defaultPrevented).toBe(false);
  });

  it("is a drawer under the text on a narrow panel, which closes to one bar with the counts", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    expect(one("[data-cards]").hasAttribute("data-wide")).toBe(false);
    expect(texts("[data-cards-hide]")).toEqual(["▾ Close"]);
    await click("[data-cards-hide]");
    expect(document.querySelector("[data-cards]")).toBeNull();
    expect(document.querySelector("[data-cards-strip]")).toBeNull();
    expect([texts("[data-cards-head] [data-count]"), texts("[data-cards-hide]")]).toEqual([["3", "1"], ["▴ Open"]]);
    await click("[data-cards-hide]");
    expect(document.querySelector("[data-cards]")).not.toBeNull();
  });

  it("remembers the filters and the hidden state per view", async () => {
    panel([kind("Notes", notes())]);
    await settle();
    await click('[data-chip="bad"]');
    await click("[data-cards-hide]");
    for (const wrapper of wrappers.splice(0)) wrapper.unmount();
    panel([kind("Notes", notes())], "read");
    await settle();
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
    for (const wrapper of wrappers.splice(0)) wrapper.unmount();
    panel([kind("Notes", notes())]);
    await settle();
    expect(document.querySelector("[data-cards]")).toBeNull();
    await click("[data-cards-hide]");
    expect(rowIds()).toEqual(["n2"]);
  });

  it("reads a remembered state it cannot use as the default one", () => {
    const stored = (value: string) => ({ getItem: () => value }) as unknown as Storage;
    const fresh = { hidden: false, off: [], filter: {} };
    expect(readCards(stored("{"), "edit")).toEqual(fresh);
    expect(readCards(stored("7"), "edit")).toEqual(fresh);
    expect(readCards(null, "edit")).toEqual(fresh);
    expect(readCards(stored('{"hidden":true,"off":["Style"],"filter":{"Style":"error"}}'), "read")).toEqual({ hidden: true, off: ["Style"], filter: { Style: "error" } });
  });
});
