import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GENRES } from "@/landing/genres";

import { FAILING, PASSING } from "./draft-dom";
import { unmountAll, stubResizeObserver } from "./helpers";
import { BOOKS, driftAnswer } from "./landing-data";
import { button, choose, expectNoNumberedReference, landingAt, settle, stubLanding, tab, text } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function landing(width = 1440, plan: Parameters<typeof landingAt>[2] = {}) {
  return landingAt(observer, width, plan);
}

describe("the landing at 1440px", () => {
  it("shows the paper search, six genre cards and Book, and the Continue list's drafts", async () => {
    await landing();
    expect(document.querySelector('input[aria-label="Find a paper: citekey, author or title"]')).not.toBeNull();
    expect([...document.querySelectorAll("[data-genre]")].map((card) => card.getAttribute("data-genre"))).toEqual([...GENRES.map((genre) => genre.id), "book"]);
    expect(document.querySelector('[data-genre="book"]')?.getAttribute("aria-disabled")).toBe("true");
    const rows = [...document.querySelectorAll('[aria-label="Drafts"] li')].map((row) => row.querySelector("span")?.textContent);
    expect(rows).toEqual(["ch-staleness", "survey", "Digital Twin Basics", "content/drafts/broken"]);
    expect(text()).toContain("Book · signed");
    expect(document.querySelector('a[aria-label="Open content/drafts/twin-basics"]')?.getAttribute("href")).toBe("#/book/content/drafts/twin-basics");
    expect(text()).toContain("Tutorial · edited 2d ago");
    expect(text()).toContain("No genre recorded · edited 2d ago");
    expect(text()).not.toContain("gone");
    expect(button(`Continue ${PASSING}`)).toBeDefined();
    expectNoNumberedReference();
  });

  it("routes the paper search's Enter to the explorer with its text, or with none", async () => {
    const { router } = await landing();
    const box = document.querySelector<HTMLInputElement>('input[type="search"][aria-label^="Find a paper"]')!;
    box.value = "  twin state ";
    box.dispatchEvent(new Event("input"));
    box.form!.requestSubmit();
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe("/corpus?q=twin+state"));
    await router.push("/");
    await settle();
    document.querySelector<HTMLFormElement>('form[aria-label="Find a paper"]')!.requestSubmit();
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe("/corpus"));
  });

  it("opens a draft from Continue, binding it only when the person chooses to", async () => {
    const { fetcher, router } = await landing();
    button(`Continue ${FAILING}`).click();
    await settle();
    button(`Let the agent write ${FAILING}`).click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(`/draft/${FAILING}`));
    const posted = (fetcher.mock.calls as unknown[][]).filter(([path]) => path === "/api/agent/scope");
    expect(posted).toHaveLength(1);
    expect(JSON.parse((posted[0]![1] as RequestInit).body as string)).toMatchObject({ draft: FAILING });
  });

  it("opens a draft read-only from Continue, and keeps the dialog open on a refused bind", async () => {
    const { fetcher, router } = await landing(1440, { scope: { status: 409, body: { detail: "This draft is open for writing in another tab" } } });
    button(`Continue ${PASSING}`).click();
    await settle();
    button(`Let the agent write ${PASSING}`).click();
    await settle();
    expect(document.querySelector('[role="dialog"] [role="alert"]')?.textContent).toContain("another tab");
    expect(router.currentRoute.value.path).toBe("/");
    button("Open read-only").click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(`/draft/${PASSING}`));
    expect((fetcher.mock.calls as unknown[][]).filter(([path]) => path === "/api/agent/scope")).toHaveLength(1);
  });

  it("lists each dossier's drift, a missing draft and an unreadable corpus", async () => {
    await landing();
    await choose("Dossiers");
    const rows = [...document.querySelectorAll('[aria-label="Dossiers"] li')].map((row) => [...row.children].map((part) => part.textContent?.trim()).join(" "));
    expect(rows).toEqual([
      "ch-staleness No drift",
      "survey 1 missing citekey, 1 renamed citekey, 1 unresolved collection, 2 candidates",
      "gone (draft missing) 1 missing citekey",
      "offline Drift unavailable",
    ]);
    expectNoNumberedReference();
  });

  it("says the Reviews tab is not yet available, with no count", async () => {
    await landing();
    await choose("Reviews");
    expect(tab("Reviews").textContent?.trim()).toBe("Reviews");
    expect(document.querySelector('[role="tabpanel"]:not([hidden])')?.textContent?.trim()).toBe("Not yet available in the webapp.");
  });

  it.each([
    ["never", "Loading the drafts…", "Checking every dossier for drift…"],
    [500, "The list could not load (500: boom).", "The list could not load (500: boom)."],
    ["offline", "This cannot load while the server is not answering.", "This cannot load while the server is not answering."],
  ] as const)("shows each tab's own state for a %s answer, and Try again asks once more", async (answered, drafts, dossiers) => {
    const { fetcher } = await landing(1440, { list: answered, drift: answered });
    expect(text()).toContain(drafts);
    await choose("Dossiers");
    expect(text()).toContain(dossiers);
    expectNoNumberedReference();
    if (answered === "never") return;
    const asked = fetcher.mock.calls.length;
    button("Try again").click();
    await choose("Drafts");
    button("Try again").click();
    await settle();
    expect(fetcher.mock.calls.length).toBe(asked + 3);
  });

  it("says there are no drafts and no dossiers yet", async () => {
    await landing(1440, { list: { dossiers: [], verb: "draft dossier list", command: "x", version: "1", dossiers_dir: "d", relpath: "d", notes: [] }, drift: driftAnswer([]), books: { ...BOOKS, books: [] } });
    expect(text()).toContain("No drafts yet. Start one from a card.");
    await choose("Dossiers");
    expect(text()).toContain("No dossiers yet. Start one from a card.");
  });
});

describe("below 900px", () => {
  it("shows the Continue list alone and opens the cards from + New", async () => {
    await landing(375);
    expect(document.querySelector("[data-genre]")).toBeNull();
    button("+ New").click();
    await settle();
    expect(document.querySelectorAll('[role="dialog"] [data-genre]')).toHaveLength(7);
    (document.querySelector('[role="dialog"] [data-genre="tutorial"]') as HTMLButtonElement).click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain("New tutorial");
    button("Close").click();
    await settle();
    button("+ New").click();
    await settle();
    button("Close").click();
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });
});

