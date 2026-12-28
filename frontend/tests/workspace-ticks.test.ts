import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MERGED } from "@/workspace/catalogue";

import { stubResizeObserver, unmountAll } from "./helpers";
import { button, settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { menu, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const GUIDED = [
  "Prepare: ✓Scope, done: –Outline, not used",
  "Draft: –Skeleton, not used: ○Content, pending: Render",
  "Review: Checks: Style: ✓Report, done",
  "Cost: Tokens",
  "Backup: Versions",
];

function palette(): HTMLElement {
  return document.querySelector("[data-step-palette]")!;
}

async function tick(id: string): Promise<void> {
  palette().querySelector<HTMLInputElement>(`[data-tick="${id}"]`)!.click();
  await settle();
}

async function openPalette(): Promise<void> {
  await stepsAt(observer);
  button("Advanced").click();
  await settle();
  button("+ Add a step").click();
  await settle();
}

describe("adding steps", () => {
  it("ticks, unticks and resets the steps in Advanced's palette, a Dossier step bringing its group", async () => {
    await openPalette();
    expect([...palette().querySelectorAll("legend")].map((found) => found.textContent)).toEqual(["Prepare", "Draft", "Review", "Cost", "Backup", "Dossier"]);
    expect(palette().querySelectorAll("input[type=checkbox]:checked")).toHaveLength(10);
    await tick("upkeep");
    expect(menu().at(-1)).toBe("Dossier: Upkeep");
    await tick("scope");
    expect(menu()[0]).toBe("Prepare: –Outline, not used");
    expect(JSON.parse(localStorage.getItem(`chitragupta.steps.${DRAFT}`)!)).not.toContain("scope");
  });

  it("finds a step by its words or a command it runs, and resets to the guided steps", async () => {
    await openPalette();
    await tick("upkeep");
    const search = palette().querySelector<HTMLInputElement>("[data-palette-search]")!;
    search.value = "verbatim locate";
    search.dispatchEvent(new Event("input"));
    await settle();
    expect([...palette().querySelectorAll("label:has([data-tick])")].map((found) => found.textContent?.trim())).toEqual(["Checksguided"]);
    search.value = "zzz";
    search.dispatchEvent(new Event("input"));
    await settle();
    expect(palette().textContent).toContain("No step matches.");
    button("Reset to guided").click();
    await settle();
    expect(localStorage.getItem(`chitragupta.steps.${DRAFT}`)).toBeNull();
    expect(menu()).toEqual(GUIDED);
    button("Done").click();
    await settle();
    expect(palette()).toBeNull();
    button("Guided").click();
    await settle();
    expect(button("+ Add a step")).toBeUndefined();
  });

  it("lists no merged step, and finds the page it went to by its old label or command", async () => {
    await openPalette();
    const search = palette().querySelector<HTMLInputElement>("[data-palette-search]")!;
    const found = () => [...palette().querySelectorAll("[data-tick]")].map((box) => box.getAttribute("data-tick"));
    expect(found().filter((id) => id === "versions" || Object.hasOwn(MERGED, id!))).toEqual(["versions"]);
    for (const words of ["rollback", "Roll back", "export", "Reviewer copy", "redline", "Mark revision", "mark-revision", "Snapshot"]) {
      search.value = words;
      search.dispatchEvent(new Event("input"));
      await settle();
      expect([words, found()]).toEqual([words, ["versions"]]);
    }
    search.value = "TL;DR";
    search.dispatchEvent(new Event("input"));
    await settle();
    expect(found()).toEqual([]);
  });

  it("shows Versions for a list kept before the merge, and rewrites the list only once a tick changes", async () => {
    const key = `chitragupta.steps.${DRAFT}`;
    const kept = '["content","snapshot","export"]';
    localStorage.setItem(key, kept);
    await stepsAt(observer);
    expect(menu()).toEqual(["Draft: ○Content, pending", "Backup: Versions"]);
    expect(localStorage.getItem(key)).toBe(kept);
    button("Advanced").click();
    await settle();
    button("+ Add a step").click();
    await settle();
    await tick("versions");
    expect(menu()).toEqual(["Draft: ○Content, pending"]);
    expect(localStorage.getItem(key)).toBe('["content"]');
  });

  it("keeps the ticks when the browser refuses its storage", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("denied");
    });
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("denied");
    });
    await stepsAt(observer, 1440, {}, "?step=upkeep");
    button("Add Upkeep to your steps").click();
    await settle();
    expect(menu().at(-1)).toBe("Dossier: Upkeep");
    expect(document.querySelector("[data-not-ticked]")).toBeNull();
    vi.restoreAllMocks();
  });
});

