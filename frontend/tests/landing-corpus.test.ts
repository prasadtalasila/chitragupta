import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { unmountAll, stubResizeObserver } from "./helpers";
import { landingAt, settle, stubLanding } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function landing(width = 1440) {
  return landingAt(observer, width);
}

describe("Find a paper's corpus button", () => {
  it("puts the corpus button in Find a paper, following its text", async () => {
    await landing();
    const form = document.querySelector<HTMLFormElement>('form[aria-label="Find a paper"]')!;
    const link = form.querySelector<HTMLAnchorElement>('a[aria-label="Open the corpus"]')!;
    expect(link.textContent?.trim()).toBe("Corpus");
    expect(link.getAttribute("href")).toBe("#/corpus/ledger");
    const box = form.querySelector<HTMLInputElement>("input")!;
    box.value = "twin";
    box.dispatchEvent(new Event("input"));
    await settle();
    expect(link.getAttribute("href")).toBe("#/corpus/search?q=twin");
  });

  it.each([1024, 375])("shows the corpus button as an icon at %ipx, 44px below 900px", async (width) => {
    await landing(width);
    const link = document.querySelector<HTMLAnchorElement>('form[aria-label="Find a paper"] a[aria-label="Open the corpus"]')!;
    expect(link.textContent?.trim()).toBe("");
    expect(link.classList.contains("size-11")).toBe(width === 375);
  });
});
