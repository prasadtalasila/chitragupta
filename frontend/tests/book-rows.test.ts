import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";

import { BOOK, bookServer } from "./book-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function bookAt(query: string) {
  const fetcher = bookServer();
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

describe("the book's command rows", () => {
  it("draws each stop's book commands as buttons in words, filling in the book", async () => {
    const { router, fetcher } = await bookAt("?stop=spec");
    const row = () => [...document.querySelectorAll("[data-run]")].map((found) => found.textContent);
    expect(row()).toEqual(["Seed the chapters", "Align"]);
    for (const [stop, said] of [
      ["chapters", ["Contract", "Status"]],
      ["assemble", ["Build", "Build the back matter", "Build the index", "Check", "Excerpt"]],
      ["signoff_2", []],
    ] as const) {
      await router.replace({ path: `/book/${BOOK}`, query: { stop } });
      await settle();
      expect(row()).toEqual(said);
    }
    await router.replace({ path: `/book/${BOOK}`, query: { stop: "assemble" } });
    await settle();
    (document.querySelector('[data-run="GET /api/draft/registry/check"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(fetcher.mock.calls.some(([path]) => path === `/api/draft/registry/check?book=${encodeURIComponent(BOOK)}`)).toBe(true));
    expect(document.querySelector('[data-field="book"]')).toBeNull();
  });

  it("seeds the chapters with the genre the form asks for, through the confirmation, and reads the pipeline again", async () => {
    const { fetcher } = await bookAt("?stop=spec");
    const before = fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length;
    (document.querySelector('[data-run="POST /api/draft/spec/seed"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.activeElement?.id).toBe("command-field-genre"));
    const genre = document.activeElement as HTMLInputElement;
    genre.value = "textbook";
    genre.dispatchEvent(new Event("input"));
    (document.querySelector("[data-run-form] form button[type=submit]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-go]:not([disabled])")).toBeTruthy());
    (document.querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(fetcher.mock.calls.map(([path]) => path)).toContain("/api/draft/spec/seed"));
    await vi.waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length).toBe(before + 1));
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/draft/spec/seed")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toMatchObject({ book: BOOK, genre: "textbook" });
  });
});
