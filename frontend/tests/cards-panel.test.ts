import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { cardsKey } from "@/cards/state";

import { all, click, expanded, Header, kind, marks, notes, one, panel, row, rowIds, texts, unmountEach } from "./cards-data";
import { settle } from "./landing-dom";

describe("the card panel", () => {
  beforeEach(() => vi.stubGlobal("innerWidth", 1440));

  afterEach(() => {
    unmountEach();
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

  it("names the views a type is offered in on its disabled chip, and shows nothing when no type has rows here", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks(), ["edit"])], "read");
    await settle();
    await click("[data-cards-hide]");
    expect(texts("[data-type-chip]")).toEqual(["Notes 3", "Marks · Edit view only"]);
    expect((one('[data-type-chip="Marks"]') as HTMLButtonElement).disabled).toBe(true);
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
    unmountEach();
    panel([kind("Marks", marks(), ["edit"])], "read");
    await settle();
    expect(document.querySelector("[data-cards-head]")).toBeNull();
    expect(document.querySelector("[data-text]")).not.toBeNull();
  });

  it("starts hidden in Read view and shown in Edit view", async () => {
    panel([kind("Notes", notes())], "read");
    await settle();
    expect(document.querySelector("[data-cards]")).toBeNull();
    unmountEach();
    panel([kind("Notes", notes())]);
    await settle();
    expect(document.querySelector("[data-cards]")).not.toBeNull();
  });

  it("lays out each type's filters inline on a wide window, and folds them under Filters below that", async () => {
    panel([kind("Notes", notes())]);
    await settle();
    expect(document.querySelector("[data-cards-filters-toggle]")).toBeNull();
    expect(texts("[data-cards-filters] [data-chip]")).toEqual(["All 3", "Bad 1", "Mild 2"]);
    unmountEach();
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
    await click('[data-chip="mild"]');
    expect(rowIds()).toEqual(["n1", "n3"]);
    await click("[data-cards-filters-toggle]");
    expect(document.querySelector("[data-cards-filters]")).toBeNull();
    vi.stubGlobal("innerWidth", 1500);
    window.dispatchEvent(new Event("resize"));
    await settle();
    expect(document.querySelector("[data-cards-filters-toggle]")).toBeNull();
    expect(document.querySelector("[data-cards-filters]")).not.toBeNull();
  });

  it("lets a multi-select type keep several filters on, the default clearing them", async () => {
    panel([kind("Notes", notes(), ["edit"], { multi: true })]);
    await settle();
    await click('[data-chip="bad"]');
    await click('[data-chip="mild"]');
    expect(all("[data-chip]").map((chip) => chip.getAttribute("aria-pressed"))).toEqual(["false", "true", "true"]);
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
    expect(JSON.parse(localStorage.getItem(cardsKey("edit"))!).filter).toEqual({ Notes: ["bad", "mild"] });
    await click('[data-chip="bad"]');
    expect(rowIds()).toEqual(["n1", "n3"]);
    await click('[data-chip="mild"]');
    expect(one('[data-chip="all"]').getAttribute("aria-pressed")).toBe("true");
    await click('[data-chip="bad"]');
    await click('[data-chip="all"]');
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
  });

  it("puts each shown type's header under the chips", async () => {
    panel([kind("Notes", notes(), ["edit"], { header: Header }), kind("Marks", marks())]);
    await settle();
    expect(texts("[data-type-header]")).toEqual(["Report: 2 days old"]);
    await click('[data-type-chip="Notes"]');
    expect(document.querySelector("[data-type-header]")).toBeNull();
  });

  it("folds rows whose words are near into one card, worst first, each closed with its quick action until opened", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    expect(all("[data-card-group]").map((group) => group.querySelectorAll("[data-card-row]").length)).toEqual([2, 1, 1]);
    expect(texts("[data-card-group] > div")).toEqual(["Lines 1–2 · 2"]);
    expect(all("[data-card-group]").map((group) => group.getAttribute("aria-label"))).toEqual(["Lines 1–2 · 2", "Line 10 · 1", "Line 20 · 1"]);
    expect(all("[data-detail]").map((found) => found.dataset.detail)).toEqual(["n3", "m1"]);
    expect(all("[data-quick]").map((found) => found.dataset.quick)).toEqual(["n2", "n1"]);
    await click('[data-fake="n1"] [data-row-toggle]');
    expect(expanded("n1")).toBe("true");
    await click('[data-quick="n2"]');
    expect(all("[data-detail]").map((found) => found.dataset.detail)).toEqual(["n2", "n1", "n3", "m1"]);
    await click("[data-card-group] > div > button");
    expect(all("[data-quick]").map((found) => found.dataset.quick)).toEqual(["n2", "n1"]);
    await click('[data-fake="n3"] [data-row-toggle]');
    expect(all("[data-quick]").map((found) => found.dataset.quick)).toEqual(["n2", "n1", "n3"]);
  });

  it("keeps a row as the person left it when its card gains or loses a neighbour", async () => {
    const rows = notes();
    panel([kind("Notes", rows)]);
    await settle();
    await click('[data-fake="n1"] [data-row-toggle]');
    await click('[data-fake="n3"] [data-row-toggle]');
    rows.value = [row("n1", 1), row("n3", 10), row("n4", 11)];
    await settle();
    expect([expanded("n1"), expanded("n3"), expanded("n4")]).toEqual(["true", "false", "false"]);
    rows.value = [row("n4", 11)];
    await settle();
    expect(expanded("n4")).toBe("true");
    rows.value = [row("n1", 1), row("n4", 11)];
    await settle();
    expect(expanded("n1")).toBe("true");
  });
});
