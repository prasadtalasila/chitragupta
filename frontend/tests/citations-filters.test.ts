import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { button, citationsAt, click, DATA, prepare, refusal, serve, settled } from "./citations-fixture";
import { at, chips, choose, clears, control, controls, field, filtersButton, labelOf, named, open, openPanel, panel, press, tick, type } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(() => {
  vi.useRealTimers();
  unmountAll();
});

describe("the filters panel", () => {
  it("draws one control for each field of the payload: year and count first, then the choices most papers have, the rest under More filters, and scrolls", async () => {
    await open();
    const drawn = await openPanel();
    const axes = ["year", "cited_by_count"].map((name) => DATA.whole.fields.find((each) => each.name === name)!);
    const often = DATA.whole.fields.filter((each) => each.kind === "choice" && each.known * 2 >= 11);
    const rest = (["choice", "range", "boolean", "text"] as const).flatMap((kind) => DATA.whole.fields.filter((each) => each.kind === kind && ![...axes, ...often].includes(each)));
    const wanted = [...axes, ...often, ...rest];
    const more = drawn.querySelector("details")!;
    expect(more.open).toBe(false);
    expect(more.querySelector("summary")!.textContent).toBe(`More filters ${rest.length}`);
    expect([...more.querySelectorAll('[role="group"][data-filter]')]).toHaveLength(rest.length);
    expect(drawn.querySelector("[data-filters-total]")).toBeNull();
    expect(controls().map(labelOf)).toEqual(wanted.map((each) => each.label));
    expect(controls().map((each) => each.dataset.filter)).toEqual(wanted.map((each) => each.kind));
    expect(drawn.querySelector("h3")?.textContent).toBe("Filters");
    expect(drawn.querySelector(".overflow-y-auto")!.contains(controls()[0]!)).toBe(true);
    expect(drawn.className).toContain("max-h-(--reka-popover-content-available-height)");
    expect(control("Work type").textContent).toContain("10 of 11");
  });

  it("gains a working control with a new field, and has none for a field the file lacks", async () => {
    const fields = [...DATA.whole.fields.filter((each) => each.name !== "fwci"), field("a:<b>", "range", { label: "A <b>", min: 0.5, max: 70 }), field("empty", "range", { known: 0 })];
    const { citations } = await open(undefined, { fields });
    await openPanel();
    expect(control("Fwci")).toBeUndefined();
    const from = named("A <b> from");
    expect([from.placeholder, named("A <b> to").placeholder]).toEqual(["0.5", "70"]);
    expect(named("EMPTY from").placeholder).toBe("");
    type(from, "3");
    await press(from, "Enter");
    expect(citations.settings.filters).toEqual(["a:<b>:3.."]);
    expect(filtersButton().textContent).toContain("Filters · 1");
    expect(chips()).toEqual(["A <b>: ≥ 3"]);
  });

  it("writes a range as the core reads it, and removes it when both ends are empty", async () => {
    const { citations } = await open();
    await openPanel();
    const [from, to] = [named("Year from"), named("Year to")];
    const steps: [HTMLInputElement, string, string[]][] = [
      [from, "2010", ["year:2010.."]],
      [to, "2020", ["year:2010..2020"]],
      [from, "", ["year:..2020"]],
      [to, "", []],
    ];
    for (const [input, text, filters] of steps) {
      type(input, text);
      await press(input, "Enter");
      expect(citations.settings.filters).toEqual(filters);
    }
  });

  it("does not send a range that runs backwards or an end that is no number, and says why", async () => {
    const { citations } = await open(at("year:..2020"));
    await openPanel();
    const from = named("Year from");
    type(from, "2021");
    await press(from, "Enter");
    expect(citations.settings.filters).toEqual(["year:..2020"]);
    expect(control("Year").textContent).toContain("From is above to.");
    expect(document.getElementById(from.getAttribute("aria-describedby")!)!.textContent).toBe("From is above to.");
    const bad = vi.spyOn(from, "validity", "get").mockReturnValue({ badInput: true } as ValidityState);
    type(from, "");
    await press(from, "Enter");
    expect(citations.settings.filters).toEqual(["year:..2020"]);
    expect(control("Year").textContent).toContain("Enter a number.");
    bad.mockRestore();
    citations.clearFilters();
    await settled();
    expect(control("Year").textContent).not.toContain("Enter a number.");
    expect([named("Year from").value, named("Year to").value]).toEqual(["", ""]);
  });

  it("adds unknown to a range, only where a paper lacks the value", async () => {
    const { citations } = await open(at("fwci:1.."));
    await openPanel();
    expect(tick("Year", "unknown")).toBeUndefined();
    await click(tick("Fwci", "unknown"));
    expect(citations.settings.filters).toEqual(["fwci:1..", "fwci:unknown"]);
    type(named("Fwci from"), "");
    await press(named("Fwci from"), "Enter");
    expect(citations.settings.filters).toEqual(["fwci:unknown"]);
    await click(tick("Fwci", "unknown"));
    expect(citations.settings.filters).toEqual([]);
  });

  it("keeps the range that holds when unknown is ticked beside one that runs backwards", async () => {
    const { citations } = await open(at("fwci:1..5"));
    await openPanel();
    for (const filters of [["fwci:1..5", "fwci:unknown"], ["fwci:1..5"]]) {
      type(named("Fwci from"), "9");
      await click(tick("Fwci", "unknown"));
      expect(citations.settings.filters).toEqual(filters);
      expect(named("Fwci from").value).toBe("1");
    }
  });

  it("writes one expression for each ticked value, and unknown, at once", async () => {
    const { citations } = await open();
    await openPanel();
    expect(control("Work type").textContent!.replace(/\s+/g, " ")).toMatch(/article ?8 ?review ?2 ?unknown ?1/);
    expect(tick("Kind", "unknown")).toBeUndefined();
    await click(tick("Work type", "article"));
    expect(citations.settings.filters).toEqual(["work_type:article"]);
    await click(tick("Work type", "unknown"));
    expect(citations.settings.filters).toEqual(["work_type:article", "work_type:unknown"]);
    await click(tick("Work type", "article"));
    expect(citations.settings.filters).toEqual(["work_type:unknown"]);
  });

  it("writes true, false and unknown for a boolean, and nothing for any", async () => {
    const { citations } = await open();
    await openPanel();
    const select = control("Retracted").querySelector("select")!;
    expect([...select.options].map((option) => option.textContent)).toEqual(["any", "yes", "no", "unknown"]);
    for (const value of ["true", "false", "unknown"]) {
      await choose(select, value);
      expect(citations.settings.filters).toEqual([`retracted:${value}`]);
    }
    await choose(select, "");
    expect(citations.settings.filters).toEqual([]);
  });

  it("writes a text to contain, or known and unknown from the select beside it", async () => {
    const { citations } = await open();
    await openPanel();
    const [input, select] = [named("Title contains"), named<HTMLSelectElement>("Title: any, known or unknown")];
    type(input, " Digital twin ");
    await press(input, "Enter");
    expect(citations.settings.filters).toEqual(["title:Digital twin"]);
    await choose(select, "unknown");
    expect(citations.settings.filters).toEqual(["title:unknown"]);
    expect(input.value).toBe("");
    await choose(select, "");
    expect(citations.settings.filters).toEqual([]);
    type(input, "known");
    await press(input, "Enter");
    expect(select.value).toBe("known");
    expect(citations.settings.filters).toEqual(["title:known"]);
  });

  it("keeps a whole expression within the route's bound of 512", async () => {
    await open();
    await openPanel();
    expect(named("Title contains").maxLength).toBe(512 - "title:".length);
    expect(named("Filter papers…").maxLength).toBe(512);
  });

  it("filters a list of more than 12 values, the ticked ones always in view", async () => {
    const choices = Array.from({ length: 13 }, (_, index) => ({ value: `Value ${index}`, count: 1 }));
    const { citations } = await open(at("many:value 3"), { fields: [field("many", "choice", { choices }), field("few", "choice", { choices: choices.slice(1) })] });
    await openPanel();
    expect(named("Find in FEW")).toBeNull();
    const shown = () => [...control("MANY").querySelectorAll("[data-value]")].map((each) => each.textContent);
    expect(shown()).toHaveLength(13);
    type(named("Find in MANY"), "VALUE 12");
    await settled();
    expect(shown()).toEqual(["Value 3", "Value 12"]);
    await click(tick("MANY", "Value 12"));
    expect(citations.settings.filters).toEqual(["many:value 3", "many:Value 12"]);
  });

  it("keeps an unticked value's row, and the focus on it, until the find text changes", async () => {
    const choices = Array.from({ length: 13 }, (_, index) => ({ value: `Value ${index}`, count: 1 }));
    const { citations } = await open(at("many:value 3", "many:unknown"), { fields: [field("many", "choice", { choices })] });
    await openPanel();
    type(named("Find in MANY"), "VALUE 12");
    await settled();
    for (const value of ["Value 3", "unknown"]) {
      tick("MANY", value).focus();
      await click(tick("MANY", value));
      expect(tick("MANY", value).checked).toBe(false);
      expect(document.activeElement).toBe(tick("MANY", value));
    }
    expect(citations.settings.filters).toEqual([]);
    type(named("Find in MANY"), "VALUE 1");
    await settled();
    expect([...control("MANY").querySelectorAll("[data-value]")].map((each) => each.textContent)).toEqual(["Value 1", "Value 10", "Value 11", "Value 12"]);
  });

  it("waits 250 ms after the last key, and sends at once on leaving the field or shutting the panel", async () => {
    const { citations, server } = await open();
    await openPanel();
    const asked = server.asks().length;
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const from = named("Year from");
    type(from, "20");
    vi.advanceTimersByTime(249);
    type(from, "2010");
    vi.advanceTimersByTime(249);
    expect(citations.settings.filters).toEqual([]);
    vi.advanceTimersByTime(1);
    await settled();
    expect(citations.settings.filters).toEqual(["year:2010.."]);
    expect(server.asks()).toHaveLength(asked + 1);
    type(from, "2011");
    from.dispatchEvent(new FocusEvent("blur"));
    expect(citations.settings.filters).toEqual(["year:2011.."]);
    type(named("Title contains"), "tw");
    named("Title contains").dispatchEvent(new FocusEvent("blur"));
    expect(citations.settings.filters).toEqual(["year:2011..", "title:tw"]);
    await settled();
    type(named("Title contains"), "twin");
    vi.useRealTimers();
    await click(filtersButton());
    expect(citations.settings.filters).toEqual(["year:2011..", "title:twin"]);
  });

  it("returns the focus to its button on Esc", async () => {
    await open();
    const drawn = await openPanel();
    expect(drawn.contains(document.activeElement)).toBe(true);
    await press(document.activeElement as HTMLElement, "Escape");
    expect(panel()).toBeNull();
    expect(document.activeElement).toBe(filtersButton());
  });

  it("stays beside the core's reason when a filter names an attribute the file lacks", async () => {
    serve((ask) => (ask.filter?.length ? Promise.reject(refusal("usage", "The network has no attribute gone.")) : Promise.resolve({ ...DATA.whole })));
    const { citations } = await citationsAt(at("gone:1"));
    expect(document.querySelector("[data-citations-view]")!.textContent).toContain("The network has no attribute gone.");
    expect(chips()).toEqual(["gone: 1"]);
    expect(clears()).toHaveLength(1);
    expect(filtersButton().textContent).toContain("Filters · 1");
    await openPanel();
    expect(controls()).toHaveLength(DATA.whole.fields.length);
    await click(button("Clear filters"));
    expect(citations.settings.filters).toEqual([]);
    expect(chips()).toEqual([]);
    expect(document.activeElement).toBe(filtersButton());
  });
});
