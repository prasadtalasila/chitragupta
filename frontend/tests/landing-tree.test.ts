import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { FAILING_TITLE, PASSING, PASSING_TITLE } from "./draft-dom";
import { unmountAll, stubResizeObserver } from "./helpers";
import { DRIFT, driftAnswer, INDEX, LIST } from "./landing-data";
import { landingAt, settle, stubLanding, tab, treeItem } from "./landing-dom";

const WAIT = { timeout: 10_000 };
vi.setConfig({ testTimeout: 15_000 });

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const PASSING_KEY = "twin-basics/ch-staleness";
const FAILING_KEY = "dt-overview/survey";

function actions(title: string): HTMLElement {
  return treeItem(title).querySelector<HTMLElement>("[data-draft-actions]")!;
}

function marks(title: string): [string, string | null][] {
  return [...actions(title).querySelectorAll<HTMLElement>("[data-drift-mark], [data-stale-mark]")].map((mark) => [mark.textContent!.trim(), mark.getAttribute("href")]);
}

describe("Continue as one tree at 1440px", () => {
  it("has no tabs, and lists each draft once with its problems and a ⋯ menu", async () => {
    await landingAt(observer);
    expect(tab("Drafts")).toBeUndefined();
    expect(tab("Dossiers")).toBeUndefined();
    expect(tab("Reviews")).toBeUndefined();
    expect([...document.querySelectorAll('[role="treeitem"][data-kind="draft"]')]).toHaveLength(2);
    expect(marks(PASSING_TITLE)).toEqual([["2 stale", `#/drafts/${PASSING_KEY}?step=checks`]]);
    expect(marks(FAILING_TITLE)).toEqual([["drift", `#/drafts/${FAILING_KEY}/-/dossier`]]);
    expect(actions(PASSING_TITLE).querySelector("[data-stale-mark]")?.getAttribute("title")).toMatch(/^2 of \d+ reports are out of date$/);
    expect(actions(PASSING_TITLE).querySelector("[data-stale-mark]")?.getAttribute("aria-label")).toBe(`2 stale: the checks of ${PASSING_TITLE}`);
    expect(actions(FAILING_TITLE).querySelector("[data-drift-mark]")?.getAttribute("aria-label")).toBe(`drift: the dossier of ${FAILING_TITLE}`);
    for (const title of [PASSING_TITLE, FAILING_TITLE]) expect(actions(title).querySelector(`button[aria-label="More for ${title}"]`)).not.toBeNull();
  });

  it("follows a mark without opening the draft's dialog", async () => {
    const { router } = await landingAt(observer);
    const mark = actions(FAILING_TITLE).querySelector<HTMLElement>("[data-drift-mark]")!;
    mark.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    mark.click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(`/drafts/${FAILING_KEY}/-/dossier`), WAIT);
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("lists the folders without a draft under the tree, not in it", async () => {
    await landingAt(observer);
    expect(document.querySelector('[role="tree"]')?.textContent).not.toContain("gone");
    const folders = document.querySelector<HTMLDetailsElement>("details[data-folders-without-draft]")!;
    expect(folders.querySelector("summary")?.textContent?.trim()).toBe("Show folders without a draft (1)");
    expect([...folders.querySelectorAll("li")].map((row) => [...row.children].map((part) => part.textContent?.trim()).join(" "))).toEqual(["gone (draft missing) 1 missing citekey"]);
  });

  it("says current, with nowhere to go, when no report is out of date", async () => {
    await landingAt(observer, 1440, { index: { drafts: INDEX.drafts.map((found) => ({ ...found, stale: 0, stale_kinds: [] })) } });
    expect(marks(PASSING_TITLE)).toEqual([["current", null]]);
    expect(actions(PASSING_TITLE).querySelector("[data-stale-mark]")?.getAttribute("title")).toBe("No report is out of date");
    expect(marks(FAILING_TITLE).map(([said]) => said)).toEqual(["drift"]);
  });

  it("keeps the ⋯ menu but no mark when the review index fails and drift is unknown", async () => {
    await landingAt(observer, 1440, { index: 500, drift: "never" });
    for (const title of [PASSING_TITLE, FAILING_TITLE]) {
      expect(marks(title)).toEqual([]);
      expect(actions(title).querySelector("button")).not.toBeNull();
    }
    expect(document.querySelector("details[data-folders-without-draft]")).toBeNull();
  });
});

describe("the drift note under the tree", () => {
  it.each([
    [{}, "Drift is unknown: the corpus could not be read."],
    [{ drift: 500 }, "Drift is unknown: The list could not load (500: boom)."],
    [{ drift: "offline" }, "Drift is unknown while the server is not answering."],
  ] as const)("says drift is unknown for %j", async (plan, said) => {
    await landingAt(observer, 1440, plan);
    expect(document.querySelector("[data-drift-note]")?.textContent).toBe(said);
  });

  it("says nothing when every dossier's corpus was read", async () => {
    await landingAt(observer, 1440, { drift: driftAnswer(DRIFT.filter((entry) => entry.corpus_available)) });
    expect(document.querySelector("[data-drift-note]")).toBeNull();
  });
});

describe("a row's ⋯ menu", () => {
  it.each([1440, 1024])("opens the draft, its dossier and its reviews at %ipx", async (width) => {
    await landingAt(observer, width);
    const more = actions(PASSING_TITLE).querySelector<HTMLButtonElement>(`button[aria-label="More for ${PASSING_TITLE}"]`)!;
    more.click();
    await settle();
    const menu = document.querySelector<HTMLElement>("[data-draft-menu]")!;
    expect([...menu.querySelectorAll("a")].map((link) => [link.textContent?.replace(/\s+/g, " ").trim(), link.getAttribute("href")])).toEqual([
      ["Open the draft", `#/drafts/${PASSING_KEY}`],
      ["Open the dossier", `#/drafts/${PASSING_KEY}/-/dossier`],
      ["Open the checks 5 · 2 stale", `#/drafts/${PASSING_KEY}?step=checks`],
    ]);
    expect(document.querySelector('[role="dialog"] h2')?.textContent ?? "").not.toContain("Open ");
  });
});

function checksOf(menu: Element) {
  const link = [...menu.querySelectorAll("a")].at(-1)!;
  return [link.textContent!.replace(/\s+/g, " ").trim(), link.getAttribute("href")];
}

describe("the ⋯ menu's states", () => {
  it("marks drift, no reviews and an unknown count, and names an untitled draft by its dossier", async () => {
    const untitled = { ...LIST, dossiers: [...LIST.dossiers, { ...LIST.dossiers[0]!, name: "loose/notes", draft: "content/drafts/loose/notes.md", title: null, folders: ["loose"] }] };
    await landingAt(observer, 1024, { list: untitled });
    actions(FAILING_TITLE).querySelector("button")!.click();
    await settle();
    let menu = document.querySelector<HTMLElement>("[data-draft-menu]")!;
    expect(menu.textContent?.replace(/\s+/g, " ")).toContain("Open the dossier drift");
    expect(menu.querySelector('[aria-disabled="true"]')).toBeNull();
    expect(checksOf(menu)).toEqual(["Open the checks no reports yet", "#/drafts/dt-overview/survey?step=checks"]);
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector('button[aria-label="More for loose/notes"]')).not.toBeNull();
    unmountAll();
    await landingAt(observer, 1024, { index: 500 });
    actions(PASSING_TITLE).querySelector("button")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(document.querySelector("[data-draft-menu]")).toBeNull();
    actions(PASSING_TITLE).querySelector("button")!.click();
    await settle();
    menu = document.querySelector<HTMLElement>("[data-draft-menu]")!;
    expect([...menu.querySelectorAll("a")].at(-1)?.textContent?.replace(/\s+/g, " ").trim()).toBe("Open the checks");
  });
});

describe("Continue below 900px", () => {
  it.each([
    [375, "line-clamp-2", "truncate"],
    [1024, "truncate", "line-clamp-2"],
  ])("at %ipx sets a name with %s", async (width, has, lacks) => {
    await landingAt(observer, width);
    if (width === 375) treeItem("No genre recorded").click();
    await settle();
    const name = treeItem(FAILING_TITLE).querySelector("[data-part=label]")!;
    expect([name.classList.contains(has), name.classList.contains(lacks)]).toEqual([true, false]);
  });

  it("shows drift and no reviews in the sheet, and closes it with Esc", async () => {
    await landingAt(observer, 375, { index: 500 });
    treeItem("No genre recorded").click();
    await settle();
    treeItem(FAILING_TITLE).click();
    await settle();
    const sheet = document.querySelector<HTMLElement>('[role="dialog"]')!;
    expect(sheet.textContent?.replace(/\s+/g, " ")).toContain("Open the dossier drift");
    expect([...sheet.querySelectorAll("a")].at(-1)?.textContent?.replace(/\s+/g, " ").trim()).toBe("Open the checks");
    sheet.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it.each([
    ["the one stale report, of several", ["agenda", "support"], ["agenda"], "?step=report"],
    ["the one stale check", ["agenda", "support"], ["support"], "?step=checks&check=support"],
    ["the one report filed, none stale", ["agenda"], [], "?step=report"],
    ["Checks when several are stale", ["agenda", "support"], ["agenda", "support"], "?step=checks"],
    ["Checks when several are filed, none stale", ["agenda", "support"], [], "?step=checks"],
  ])("opens %s", async (_, filed_kinds, stale_kinds, query) => {
    await landingAt(observer, 1440, { index: { drafts: [{ draft: PASSING, reports: filed_kinds.length, stale: stale_kinds.length, filed_kinds, stale_kinds }] } });
    const at = `#/drafts/${PASSING_KEY}${query}`;
    const mark = actions(PASSING_TITLE).querySelector("[data-stale-mark]");
    expect(mark?.getAttribute("href") ?? null).toBe(stale_kinds.length ? at : null);
    actions(PASSING_TITLE).querySelector<HTMLElement>("button")!.click();
    await settle();
    expect([...document.querySelectorAll("[data-draft-menu] a")].at(-1)?.getAttribute("href")).toBe(at);
  });

  it("opens the checks from the sheet for a draft with none", async () => {
    await landingAt(observer, 375);
    treeItem("No genre recorded").click();
    await settle();
    treeItem(FAILING_TITLE).click();
    await settle();
    expect(checksOf(document.querySelector('[role="dialog"]')!)).toEqual(["Open the checks no reports yet", "#/drafts/dt-overview/survey?step=checks"]);
  });

  it("opens a bottom sheet with the three choices on tapping a row", async () => {
    const { router } = await landingAt(observer, 375);
    treeItem(PASSING_TITLE).click();
    await settle();
    const sheet = document.querySelector<HTMLElement>('[role="dialog"]')!;
    expect(sheet.textContent).toContain(PASSING_TITLE);
    expect([...sheet.querySelectorAll("a")].map((link) => link.textContent?.replace(/\s+/g, " ").trim())).toEqual(["Open the draft", "Open the dossier", "Open the checks 5 · 2 stale"]);
    expect([...sheet.querySelectorAll("a")].every((link) => link.classList.contains("min-h-11"))).toBe(true);
    [...sheet.querySelectorAll("a")][0]!.click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(`/drafts/${PASSING_KEY}`), WAIT);
  });
});
