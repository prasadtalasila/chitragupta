import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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
  "Draft: –Skeleton, not used: ○Content, pending: References: Render",
  "Review: Style: Text overlap: ✓Report, done",
  "Cost: Tokens",
  "Backup: Snapshot: Versions: Roll back: Restore: Reviewer copy",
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
    expect(palette().querySelectorAll("input[type=checkbox]:checked")).toHaveLength(15);
    await tick("status");
    expect(menu().at(-1)).toBe("Dossier: Status");
    await tick("scope");
    expect(menu()[0]).toBe("Prepare: –Outline, not used");
    expect(JSON.parse(localStorage.getItem(`chitragupta.steps.${DRAFT}`)!)).not.toContain("scope");
  });

  it("finds a step by its words or a command it runs, and resets to the guided steps", async () => {
    await openPalette();
    await tick("status");
    const search = palette().querySelector<HTMLInputElement>("[data-palette-search]")!;
    search.value = "verbatim locate";
    search.dispatchEvent(new Event("input"));
    await settle();
    expect([...palette().querySelectorAll("label:has([data-tick])")].map((found) => found.textContent?.trim())).toEqual(["Verbatim"]);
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

  it("keeps the ticks when the browser refuses its storage", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("denied");
    });
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("denied");
    });
    await stepsAt(observer, 1440, {}, "?step=brief");
    button("Add Brief to your steps").click();
    await settle();
    expect(menu().at(-1)).toBe("Dossier: Brief");
    expect(document.querySelector("[data-not-ticked]")).toBeNull();
    vi.restoreAllMocks();
  });
});

