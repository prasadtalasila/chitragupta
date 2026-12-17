import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { FAILING_TITLE, PASSING_TITLE } from "./draft-dom";
import { unmountAll, stubResizeObserver } from "./helpers";
import { DRIFT, driftAnswer, INDEX, LIST } from "./landing-data";
import { landingAt, settle, stubLanding, tab, treeItem } from "./landing-dom";

// Navigation loads route chunks lazily, which outruns vi.waitFor's 1 s default when the whole suite runs in parallel.
const WAIT = { timeout: 10_000 };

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

function chip(title: string, name: string): HTMLElement {
  return [...actions(title).querySelectorAll<HTMLElement>("a, [aria-disabled]")].find((found) => found.textContent?.replace(/\s+/g, " ").trim().startsWith(name))!;
}

describe("Continue as one tree at 1440px", () => {
  it("has no tabs, lists each draft once, and gives each row Draft, Dossier and Reviews", async () => {
    await landingAt(observer);
    expect(tab("Drafts")).toBeUndefined();
    expect(tab("Dossiers")).toBeUndefined();
    expect(tab("Reviews")).toBeUndefined();
    expect([...document.querySelectorAll('[role="treeitem"][data-kind="draft"]')]).toHaveLength(2);
    expect(chip(PASSING_TITLE, "Draft").getAttribute("href")).toBe(`#/drafts/${PASSING_KEY}`);
    expect(chip(PASSING_TITLE, "Dossier").getAttribute("href")).toBe(`#/drafts/${PASSING_KEY}/-/dossier`);
    expect(chip(PASSING_TITLE, "Reviews").getAttribute("href")).toBe(`#/drafts/${PASSING_KEY}/-/reviews`);
    expect(chip(PASSING_TITLE, "Reviews").textContent?.replace(/\s+/g, " ").trim()).toBe("Reviews · 5");
    expect(["Draft", "Dossier", "Reviews"].map((name) => chip(PASSING_TITLE, name).getAttribute("aria-label"))).toEqual([
      `Draft: ${PASSING_TITLE}`,
      `Dossier: ${PASSING_TITLE}`,
      `Reviews · 5: ${PASSING_TITLE}`,
    ]);
  });

  it("marks a drifted dossier's chip and disables Reviews for a draft with none", async () => {
    await landingAt(observer);
    expect(chip(FAILING_TITLE, "Dossier").textContent?.replace(/\s+/g, " ").trim()).toBe("Dossier · drift");
    expect(chip(PASSING_TITLE, "Dossier").textContent?.trim()).toBe("Dossier");
    const none = chip(FAILING_TITLE, "No reviews");
    expect(none.tagName).not.toBe("A");
    expect(none.getAttribute("aria-disabled")).toBe("true");
    expect(none.getAttribute("aria-label")).toBe(`No reviews: ${FAILING_TITLE}`);
    expect(chip(FAILING_TITLE, "Dossier").getAttribute("aria-label")).toBe(`Dossier · drift: ${FAILING_TITLE}`);
  });

  it("follows a chip without opening the draft's dialog", async () => {
    const { router } = await landingAt(observer);
    chip(PASSING_TITLE, "Dossier").dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    chip(PASSING_TITLE, "Dossier").click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(`/drafts/${PASSING_KEY}/-/dossier`), WAIT);
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("lists the folders without a draft under the tree, not in it", async () => {
    await landingAt(observer);
    expect(document.querySelector('[role="tree"]')?.textContent).not.toContain("gone");
    const folders = document.querySelector<HTMLDetailsElement>("details[data-folders-without-draft]")!;
    expect(folders.querySelector("summary")?.textContent?.trim()).toBe("Show folders without a draft (1)");
    expect([...folders.querySelectorAll("li")].map((row) => [...row.children].map((part) => part.textContent?.trim()).join(" "))).toEqual(["gone (draft missing) 1 missing citekey"]);
  });

  it("marks a draft's reviews stale, or current when none is older than the draft", async () => {
    await landingAt(observer, 1440);
    expect(texts(PASSING_TITLE)).toContain("2 stale");
    const calm = { drafts: INDEX.drafts.map((found) => ({ ...found, stale: 0 })) };
    unmountAll();
    await landingAt(observer, 1440, { index: calm });
    expect(texts(PASSING_TITLE)).toContain("current");
    expect(texts(FAILING_TITLE)).not.toContain("current");
  });

  it("keeps the tree with chips but no counts when the review index fails, and no drift mark while drift is unknown", async () => {
    await landingAt(observer, 1440, { index: 500, drift: "never" });
    expect(chip(PASSING_TITLE, "Reviews").textContent?.trim()).toBe("Reviews");
    expect(chip(PASSING_TITLE, "Reviews").getAttribute("aria-label")).toBe(`Reviews: ${PASSING_TITLE}`);
    expect(chip(FAILING_TITLE, "Reviews").getAttribute("href")).toBe(`#/drafts/${FAILING_KEY}/-/reviews`);
    expect(chip(FAILING_TITLE, "Dossier").textContent?.trim()).toBe("Dossier");
    expect(document.querySelector("details[data-folders-without-draft]")).toBeNull();
  });
});

function texts(title: string): string[] {
  return [...treeItem(title).querySelectorAll("[data-stale-mark]")].map((mark) => mark.textContent?.trim() ?? "");
}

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

describe("Continue at 900 to 1199px", () => {
  it("folds the three into a ⋯ menu per row", async () => {
    await landingAt(observer, 1024);
    expect(actions(PASSING_TITLE).querySelector("a")).toBeNull();
    const more = actions(PASSING_TITLE).querySelector<HTMLButtonElement>(`button[aria-label="More for ${PASSING_TITLE}"]`)!;
    more.click();
    await settle();
    const menu = document.querySelector<HTMLElement>("[data-draft-menu]")!;
    expect([...menu.querySelectorAll("a")].map((link) => [link.textContent?.replace(/\s+/g, " ").trim(), link.getAttribute("href")])).toEqual([
      ["Open the draft", `#/drafts/${PASSING_KEY}`],
      ["Open the dossier", `#/drafts/${PASSING_KEY}/-/dossier`],
      ["Open reviews 5 · 2 stale", `#/drafts/${PASSING_KEY}/-/reviews`],
    ]);
    expect(document.querySelector('[role="dialog"] h2')?.textContent ?? "").not.toContain("Open ");
  });
});

describe("the ⋯ menu's states", () => {
  it("marks drift, no reviews and an unknown count, and names an untitled draft by its dossier", async () => {
    const untitled = { ...LIST, dossiers: [...LIST.dossiers, { ...LIST.dossiers[0]!, name: "loose/notes", draft: "content/drafts/loose/notes.md", title: null, folders: ["loose"] }] };
    await landingAt(observer, 1024, { list: untitled });
    actions(FAILING_TITLE).querySelector("button")!.click();
    await settle();
    let menu = document.querySelector<HTMLElement>("[data-draft-menu]")!;
    expect(menu.textContent?.replace(/\s+/g, " ")).toContain("Open the dossier drift");
    expect(menu.querySelector('[aria-disabled="true"]')?.textContent?.trim()).toBe("No reviews");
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
    expect([...menu.querySelectorAll("a")].at(-1)?.textContent?.replace(/\s+/g, " ").trim()).toBe("Open reviews");
  });
});

describe("Continue below 900px", () => {
  it("shows drift and no reviews in the sheet, and closes it with Esc", async () => {
    await landingAt(observer, 375, { index: 500 });
    treeItem("No genre recorded").click();
    await settle();
    treeItem(FAILING_TITLE).click();
    await settle();
    const sheet = document.querySelector<HTMLElement>('[role="dialog"]')!;
    expect(sheet.textContent?.replace(/\s+/g, " ")).toContain("Open the dossier drift");
    expect([...sheet.querySelectorAll("a")].at(-1)?.textContent?.replace(/\s+/g, " ").trim()).toBe("Open reviews");
    sheet.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("says no reviews in the sheet for a draft with none", async () => {
    await landingAt(observer, 375);
    treeItem("No genre recorded").click();
    await settle();
    treeItem(FAILING_TITLE).click();
    await settle();
    expect(document.querySelector('[role="dialog"] [aria-disabled="true"]')?.textContent?.trim()).toBe("No reviews");
  });

  it("opens a bottom sheet with the three choices on tapping a row", async () => {
    const { router } = await landingAt(observer, 375);
    treeItem(PASSING_TITLE).click();
    await settle();
    const sheet = document.querySelector<HTMLElement>('[role="dialog"]')!;
    expect(sheet.textContent).toContain(PASSING_TITLE);
    expect([...sheet.querySelectorAll("a")].map((link) => link.textContent?.replace(/\s+/g, " ").trim())).toEqual(["Open the draft", "Open the dossier", "Open reviews 5 · 2 stale"]);
    expect([...sheet.querySelectorAll("a")].every((link) => link.classList.contains("min-h-11"))).toBe(true);
    [...sheet.querySelectorAll("a")][0]!.click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(`/drafts/${PASSING_KEY}`), WAIT);
  });
});
