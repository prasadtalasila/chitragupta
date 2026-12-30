import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { cardsKey } from "@/cards/state";

import { all, click, expanded, HEAD, kind, marks, menu, MENU, Messages, notes, one, panel, Report, row, rowIds, texts, unmountEach } from "./cards-data";
import { settle } from "./landing-dom";

describe("the card panel", () => {
  beforeEach(() => vi.stubGlobal("innerWidth", 1440));

  afterEach(() => {
    unmountEach();
    document.body.innerHTML = "";
    localStorage.clear();
  });

  it("puts a capsule per type with its name, and hides a type's rows while its capsule is off", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    expect(texts(`${HEAD} > div > span`)).toEqual(["Cards · 4"]);
    expect(texts(`${HEAD} [data-type-chip]`)).toEqual(["Notes", "Marks"]);
    await click(`${HEAD} [data-type-chip="Notes"]`);
    expect(one(`${HEAD} [data-type-chip="Notes"]`).getAttribute("aria-pressed")).toBe("false");
    expect(one(`${HEAD} [data-type-chip="Notes"]`).className).toContain("line-through");
    expect(rowIds()).toEqual(["m1"]);
    expect(JSON.parse(localStorage.getItem(cardsKey("edit"))!).off).toEqual(["Notes"]);
    await click(`${HEAD} [data-type-chip="Notes"]`);
    expect(rowIds()).toEqual(["n2", "n1", "n3", "m1"]);
  });

  it("greys an off type's section in the menu, and gives its filters back when it is on again", async () => {
    panel([kind("Notes", notes(), ["edit"], { multi: true, report: Report }), kind("Marks", marks())]);
    await settle();
    await menu();
    await click(`${MENU} [data-chip="bad"]`);
    await click(`${MENU} [data-chip="mild"]`);
    await click(`${MENU} [data-type-chip="Notes"]`);
    const section = one(`${MENU} [data-menu-section="Notes"]`);
    expect(one(`${HEAD} [data-type-chip="Notes"]`).getAttribute("aria-pressed")).toBe("false");
    expect(all(`${MENU} [aria-label="Notes"] [data-chip]`).map((chip) => (chip as HTMLButtonElement).disabled)).toEqual([true, true, true]);
    expect(section.querySelector("[inert]")!.className).toContain("opacity-60");
    expect(section.querySelector("[inert] [data-type-report]")).not.toBeNull();
    expect(rowIds()).toEqual(["m1"]);
    await click(`${MENU} [data-type-chip="Notes"]`);
    expect(section.querySelector("[inert]")).toBeNull();
    expect(all(`${MENU} [aria-label="Notes"] [data-chip]`).map((chip) => chip.getAttribute("aria-pressed"))).toEqual(["false", "true", "true"]);
    expect(rowIds()).toEqual(["n2", "n1", "n3", "m1"]);
  });

  it("says once under the capsules why some types are off in this view, by reason", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks(), ["edit"]), kind("Style", marks(), ["edit"])], "read");
    await settle();
    const [line, ...more] = all("[data-types-off]");
    expect([line!.textContent, more, line!.className]).toEqual(["Marks, Style: Edit view only", [], "text-muted-foreground text-xs"]);
    const chips = all(`${HEAD} [data-type-chip]`);
    expect(chips.map((chip) => chip.getAttribute("aria-describedby"))).toEqual([null, line!.id, line!.id]);
    expect(chips.at(-1)!.compareDocumentPosition(line!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("draws no such line when every type is in this view, also with a capsule turned off by hand", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks(), ["edit"])]);
    await settle();
    await click(`${HEAD} [data-type-chip="Notes"]`);
    expect(all("[data-types-off]")).toEqual([]);
    expect(one(`${HEAD} [data-type-chip="Notes"]`).getAttribute("aria-describedby")).toBeNull();
  });

  it.each([
    ["a report", { report: Report }],
    ["a note that says it", { note: "Edit view only · not saved" }],
  ])("says once in the menu why a type with %s is off, and points its capsule there", async (_what, extra) => {
    panel([kind("Notes", notes()), kind("Marks", marks(), ["edit"], extra)], "read");
    await settle();
    await menu();
    const section = one(`${MENU} [data-menu-section="Marks"]`);
    const line = document.getElementById(section.querySelector("[data-type-chip]")!.getAttribute("aria-describedby")!)!;
    expect(line.textContent).toBe("Edit view only");
    expect([section.contains(line), line.closest("[inert]")]).toEqual([true, null]);
    expect(section.textContent!.split("Edit view only")).toHaveLength(2);
    expect(one(`${MENU} [data-menu-section="Notes"] [data-type-chip]`).getAttribute("aria-describedby")).toBeNull();
    const ids = all("[id]").map((found) => found.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("keeps every capsule to ten characters, a count of 100 or more shown as 99+", async () => {
    const many = Array.from({ length: 150 }, (_, index) => row(`x${index}`, index + 1, 2));
    panel([kind("Notes", { value: many } as never, ["edit"], { filters: [{ key: "all", label: "All", test: () => true }, { key: "absent", label: "Absent", test: () => true }] })]);
    await settle();
    await menu();
    expect(texts(`${MENU} [data-chip]`)).toEqual(["All 99+", "Absent 99+"]);
    expect(texts(`${MENU} [data-chip], [data-type-chip]`).every((found) => found.length <= 10)).toBe(true);
  });

  it("names the views a type is offered in on its disabled capsule, and shows nothing when no type has rows here", async () => {
    panel([kind("Notes", notes()), kind("Marks", marks(), ["edit"], { note: "Edit view only" })], "read");
    await settle();
    await click("[data-cards-hide]");
    expect(texts(`${HEAD} [data-type-chip]`)).toEqual(["Notes", "Marks"]);
    expect((one(`${HEAD} [data-type-chip="Marks"]`) as HTMLButtonElement).disabled).toBe(true);
    expect(one(`${HEAD} [data-type-chip="Marks"]`).title).toBe("Edit view only");
    await menu();
    expect((one(`${MENU} [data-type-chip="Marks"]`) as HTMLButtonElement).disabled).toBe(true);
    expect(one(`${MENU} [data-menu-section="Marks"]`).textContent).toContain("Edit view only");
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
    unmountEach();
    panel([kind("Marks", marks(), ["edit"])], "read");
    await settle();
    expect(document.querySelector(HEAD)).toBeNull();
    expect(document.querySelector("[data-text]")).not.toBeNull();
  });

  it("starts hidden in Read view and shown in Edit view", async () => {
    panel([kind("Notes", notes())], "read");
    await settle();
    expect(document.querySelector('[aria-label="Cards"]')).toBeNull();
    unmountEach();
    panel([kind("Notes", notes())]);
    await settle();
    expect(document.querySelector('[aria-label="Cards"]')).not.toBeNull();
  });

  it("keeps the header in the card column, after the text", async () => {
    panel([kind("Notes", notes(), ["edit"], { messages: Messages })]);
    await settle();
    const head = one(HEAD);
    expect(head.parentElement!.hasAttribute("data-cards")).toBe(true);
    expect(one("[data-text]").compareDocumentPosition(head) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(all("[data-cards-head], [data-cards-filters-toggle], [data-type-chip], [data-fake-toast]").every((found) => one("[data-cards]").contains(found))).toBe(true);
  });

  it("holds every filter in one menu, a section per type in the panel's order, counting the filters changed", async () => {
    panel([kind("Notes", notes(), ["edit"], { report: Report }), kind("Marks", marks(), ["edit"], { multi: true, additive: true, note: "re-checks after each save" })]);
    await settle();
    expect(document.querySelector("[data-chip]")).toBeNull();
    expect(texts("[data-cards-filters-toggle]")).toEqual(["Filters ▾"]);
    await menu();
    expect(all(`${MENU} [data-menu-section]`).map((section) => section.dataset.menuSection)).toEqual(["Notes", "Marks"]);
    expect(texts(`${MENU} [aria-label="Notes"] [data-chip]`)).toEqual(["All 3", "Bad 1", "Mild 2"]);
    expect(texts(`${MENU} [data-type-report]`)).toEqual(["Report: 2 days old Run…"]);
    expect(one(`${MENU} [data-menu-section="Marks"]`).textContent).toContain("re-checks after each save");
    await click(`${MENU} [data-chip="bad"]`);
    expect(one(`${MENU} [data-chip="bad"]`).getAttribute("aria-pressed")).toBe("true");
    expect(texts("[data-cards-filters-toggle]")).toEqual(["Filters ▾ (1 on)"]);
    expect(rowIds()).toEqual(["n2", "m1"]);
    await click(`${MENU} [aria-label="Marks"] [data-chip="mild"]`);
    await click(`${MENU} [aria-label="Marks"] [data-chip="all"]`);
    expect(texts("[data-cards-filters-toggle]")).toEqual(["Filters ▾ (3 on)"]);
    await click(`${MENU} [data-fake-run]`);
    expect(document.querySelector(MENU)).toBeNull();
  });

  it("opens the menu on a type's section from its status dot, and Esc closes it onto Filters", async () => {
    const statusOf = (text: string) => () => ({ text, state: "stale" as const });
    panel([kind("Notes", notes(), ["edit"], { status: statusOf("Notes stale") }), kind("Marks", marks(), ["edit"], { status: () => null }), kind("Other", marks(), ["edit"], { status: statusOf("Other 2 d") })]);
    await settle();
    expect(texts("[data-cards-status] [data-status-dot]")).toEqual(["Notes stale", "Other 2 d"]);
    expect(one("[data-cards-status]").textContent!.replace(/\s+/g, "")).toBe("Notesstale·Other2d");
    expect([...one("[data-cards-status]").children].map((item) => item.textContent!.replace(/\s+/g, ""))).toEqual(["Notesstale", "·Other2d"]);
    expect([one('[data-status-dot="Other"]').getAttribute("aria-haspopup"), one('[data-status-dot="Other"]').getAttribute("aria-label")]).toEqual(["dialog", "Other 2 d: open the Other filters and report"]);
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    await click('[data-status-dot="Other"]');
    await vi.waitFor(() => expect(scrolled).toHaveBeenCalledTimes(1));
    expect(scrolled.mock.contexts).toEqual([one('[data-menu-section="Other"]')]);
    delete (Element.prototype as Partial<Element>).scrollIntoView;
    expect(document.activeElement).toBe(one(`${MENU} [data-menu-section="Other"] [data-type-chip]`));
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector(MENU)).toBeNull();
    expect(document.activeElement).toBe(one("[data-cards-filters-toggle]"));
    await menu();
    expect(document.activeElement).not.toBe(one(`${MENU} [data-menu-section="Other"] [data-type-chip]`));
  });

  it("colours a status dot green when current, amber when stale or busy, and grey when there is no report", async () => {
    const states = ["ok", "stale", "busy", "none"] as const;
    panel(states.map((state) => kind(state, marks(), ["edit"], { status: () => ({ text: state, state }) })));
    await settle();
    expect(all("[data-status-dot] > span").map((dot) => dot.className.split(" ").find((name) => name.startsWith("bg-")))).toEqual(["bg-status-ok", "bg-status-warn", "bg-status-warn", "bg-muted-foreground"]);
  });

  it("puts a type's live message once under the status line, where its Undo still works", async () => {
    panel([kind("Notes", notes(), ["edit"], { messages: Messages, status: () => ({ text: "Notes current", state: "ok" }) }), kind("Marks", marks())]);
    await settle();
    expect(texts("[data-fake-toast]")).toEqual(["Accepted n1 · Undo"]);
    expect(one("[data-cards-status]").compareDocumentPosition(one("[data-fake-toast]")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await click("[data-fake-toast] button");
    expect(document.querySelector("[data-fake-toast]")).toBeNull();
    await click(`${HEAD} [data-type-chip="Notes"]`);
    expect(document.querySelector("[data-cards-status]")).toBeNull();
  });

  it("reads the hidden, off and filter state stored before the header moved", async () => {
    localStorage.setItem(cardsKey("edit"), JSON.stringify({ hidden: false, off: ["Marks"], filter: { Notes: ["bad"] } }));
    panel([kind("Notes", notes()), kind("Marks", marks())]);
    await settle();
    expect(rowIds()).toEqual(["n2"]);
    expect(one(`${HEAD} [data-type-chip="Marks"]`).getAttribute("aria-pressed")).toBe("false");
    expect(texts("[data-cards-filters-toggle]")).toEqual(["Filters ▾ (1 on)"]);
  });

  it("lets a multi-select type keep several filters on, the default clearing them", async () => {
    panel([kind("Notes", notes(), ["edit"], { multi: true })]);
    await settle();
    await menu();
    await click(`${MENU} [data-chip="bad"]`);
    await click(`${MENU} [data-chip="mild"]`);
    expect(all(`${MENU} [data-chip]`).map((chip) => chip.getAttribute("aria-pressed"))).toEqual(["false", "true", "true"]);
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
    expect(JSON.parse(localStorage.getItem(cardsKey("edit"))!).filter).toEqual({ Notes: ["bad", "mild"] });
    await click(`${MENU} [data-chip="bad"]`);
    expect(rowIds()).toEqual(["n1", "n3"]);
    await click(`${MENU} [data-chip="mild"]`);
    expect(one(`${MENU} [data-chip="all"]`).getAttribute("aria-pressed")).toBe("true");
    await click(`${MENU} [data-chip="bad"]`);
    await click(`${MENU} [data-chip="all"]`);
    expect(rowIds()).toEqual(["n2", "n1", "n3"]);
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

  it("keeps a card and the focus in it when a row that arrives late is placed first on it", async () => {
    const late = marks();
    late.value = [];
    panel([kind("Notes", notes()), kind("Marks", late)]);
    await settle();
    const [card, button] = [one("[data-card-group]"), one('[data-quick="n1"]')];
    button.focus();
    late.value = [row("m0", 0)];
    await settle();
    expect(texts("[data-card-group] > div")).toEqual(["Lines 1–2 · 3"]);
    expect(one("[data-card-group]")).toBe(card);
    expect(document.activeElement).toBe(button);
  });
});
