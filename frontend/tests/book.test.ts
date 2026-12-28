import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useBookStore } from "@/stores/book";
import { useLayoutStore } from "@/stores/layout";

import { BOOK, bookServer, type BookPlan, nextOf, pipeline } from "./book-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, tab, text } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function bookAt(width = 1440, plan: BookPlan = {}, query = "") {
  const fetcher = bookServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

function subway(): string[] {
  return [...document.querySelectorAll('nav[aria-label="Book pipeline"] a')].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
}

function link(name: string): HTMLAnchorElement {
  return [...document.querySelectorAll<HTMLAnchorElement>('nav[aria-label="Book pipeline"] a')].find((found) => found.textContent!.includes(name))!;
}

function dialogText(): string {
  return [...document.querySelectorAll('[role="dialog"]')].at(-1)?.textContent ?? "";
}

describe("the book at 1440px", () => {
  it("draws the four stages as the pipeline says, the current one marked", async () => {
    await bookAt();
    expect(subway()).toEqual(["!Outline, changed since sign-off", "○Chapters, pending", "○Assemble, blocked", "○Read, pending"]);
    expect(link("Outline").getAttribute("aria-current")).toBe("step");
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("Digital Twin Basics · Book");
    expect(text()).toContain("sign the outline again; Staleness changed.");
    expect(text()).toContain("No longer in the outline: ch-old");
    expect(button("Sign the outline…").disabled).toBe(false);
    expectNoNumberedReference();
  });

  it("shows each stop's panel, and moves along the subway by key", async () => {
    const { router } = await bookAt();
    for (const [stop, said] of [
      ["outline", "2 parts · 2 chapters"],
      ["chapters", "Keeping It Honest"],
      ["assemble", "sign the outline before assembling."],
      ["read", "there is nothing to read yet."],
    ] as const) {
      await router.replace({ path: `/book/${BOOK}`, query: { stop } });
      await vi.dynamicImportSettled();
      await settle();
      expect(text()).toContain(said);
    }
    link("Outline").focus();
    link("Outline").dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    expect(document.activeElement).toBe(link("Chapters"));
    link("Chapters").dispatchEvent(new KeyboardEvent("keydown", { key: "q", bubbles: true }));
    expect(document.activeElement).toBe(link("Chapters"));
  });
});

describe("the book's states and tiers", () => {
  it.each([
    ["never", "Loading the book's pipeline…"],
    [500, "The list could not load (500: boom)."],
  ] as const)("says it is loading or why it failed", async (answered, said) => {
    await bookAt(1440, { pipeline: answered });
    expect(text()).toContain(said);
  });

  it("keeps the pipeline loaded earlier while the server is not answering", async () => {
    const { fetcher, pinia } = await bookAt(1440, {}, "?stop=assemble");
    fetcher.mockImplementation(() => Promise.reject(new TypeError("network")));
    await useBookStore(pinia).refresh(BOOK);
    await settle();
    expect(text()).toContain("this pipeline was loaded earlier");
  });

  it("draws an outline that does not parse as a stop with its problems", async () => {
    const broken = pipeline({ title: null, spec: null, units: null, current: "spec", stops: [{ id: "spec", label: "Spec", state: "problems", detail: "[spec] a problem\n1 problem(s) in /abs/spec.md.", next: nextOf("fix-outline", "fix the outline.", "outline") }, ...pipeline().stops.slice(1)] });
    await bookAt(1440, { pipeline: broken });
    expect(text()).toContain("[spec] a problem");
    expect(text()).not.toContain("/abs/spec.md");
    expect(subway()).toHaveLength(4);
    expect(subway()[0]).toBe("!Outline, has problems");
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe(`${BOOK} · Book`);
  });

  it("draws the stop's own words for the Chapters stage of an outline that does not parse", async () => {
    await bookAt(1440, { pipeline: pipeline({ title: null, spec: null, units: null }) }, "?stop=chapters");
    expect(document.querySelector("[data-chapters]")).toBeNull();
    expect(text()).toContain("1 / 2");
  });

  it("draws the stop's own words in the bottom sheet at 375px for a Chapters stage the outline gives no units", async () => {
    await bookAt(375, { pipeline: pipeline({ title: null, spec: null, units: null }) });
    link("Chapters").click();
    await settle();
    expect(dialogText()).toContain("1 / 2");
    expect(document.querySelector('[role="dialog"] [data-chapters]')).toBeNull();
  });

  it("draws one dot per stage at 1024px, each named in full, and no dot per chapter", async () => {
    const { router } = await bookAt(1024);
    expect(useLayoutStore().tier).toBe("medium");
    const dots = [...document.querySelectorAll('nav[aria-label="Book pipeline, dots"] button')];
    expect(dots.map((found) => found.getAttribute("aria-label"))).toEqual(["Show the book pipeline", "Outline, changed since sign-off", "Chapters, pending", "Assemble, blocked", "Read, pending"]);
    button("Chapters, pending").click();
    await settle();
    expect(router.currentRoute.value.query).toMatchObject({ stop: "chapters" });
    expect(document.querySelector("[data-chapters]")).not.toBeNull();
    button("Assemble, blocked").click();
    await settle();
    expect(router.currentRoute.value.query.stop).toBe("assemble");
  });

  it("is the Book tab at 375px, a choice opening its panel in a bottom sheet that Esc closes", async () => {
    await bookAt(375);
    expect([...document.querySelectorAll('[role="tab"]')].map((found) => found.textContent?.trim())).toEqual(["Book", "Agent"]);
    expect(tab("Book").getAttribute("aria-selected")).toBe("true");
    link("Assemble").click();
    await settle();
    expect(dialogText()).toContain("sign the outline before assembling");
    document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    link("Chapters").click();
    await settle();
    expect(dialogText()).toContain("Chapters by part");
    expect(document.querySelector('[role="dialog"] th[scope="col"]')).not.toBeNull();
    expect([...document.querySelectorAll('[role="dialog"] thead th')].map((found) => found.textContent?.trim())).not.toContain("Gate");
  });

  it("opens the stage already in the address at 375px too, as after a reload, and again once closed", async () => {
    await bookAt(375, {}, "?stop=chapters");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    for (let round = 0; round < 2; round++) {
      link("Chapters").click();
      await settle();
      expect(dialogText()).toContain("Chapters by part");
      document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await settle();
      expect(document.querySelector('[role="dialog"]')).toBeNull();
    }
  });

  it("asks the pipeline once more for the refreshes asked while a read is in flight", async () => {
    const { fetcher, pinia } = await bookAt(1440, {}, "?stop=assemble");
    const asked = () => fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length;
    const before = asked();
    const books = useBookStore(pinia);
    await Promise.all([books.refresh(BOOK), books.refresh(BOOK), books.refresh(BOOK)]);
    expect(asked()).toBe(before + 2);
  });

  it("draws no panel for a stop the pipeline does not hold at 1440px", async () => {
    await bookAt(1440, {}, "?stop=nowhere");
    expect(document.querySelector("[data-outline], [data-chapters]")).toBeNull();
    expect(subway()).toHaveLength(4);
  });

  it("opens no sheet for a stop the pipeline does not hold at 375px", async () => {
    const { router } = await bookAt(375);
    await router.replace({ path: `/book/${BOOK}`, query: { stop: "nowhere" } });
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });
});
