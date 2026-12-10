import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GENRES } from "@/landing/genres";

import { FAILING, FAILING_TITLE, PASSING, PASSING_TITLE } from "./draft-dom";
import { unmountAll, stubResizeObserver } from "./helpers";
import { BOOKS, driftAnswer } from "./landing-data";
import { button, choose, expectNoNumberedReference, landingAt, settle, stubLanding, tab, text, treeItem, treeLabels } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function landing(width = 1440, plan: Parameters<typeof landingAt>[2] = {}) {
  return landingAt(observer, width, plan);
}

describe("the landing at 1440px", () => {
  it("shows the paper search, six genre cards and Book, and the drafts as genre, folder and title", async () => {
    await landing();
    expect(document.querySelector('input[aria-label="Find a paper: citekey, author or title"]')).not.toBeNull();
    expect([...document.querySelectorAll("[data-genre]")].map((card) => card.getAttribute("data-genre"))).toEqual([...GENRES.map((genre) => genre.id), "book"]);
    expect(document.querySelector('[data-genre="book"]')?.getAttribute("aria-disabled")).toBeNull();
    expect(document.querySelector('[role="tree"]')?.getAttribute("aria-label")).toBe("Drafts");
    expect(treeLabels()).toEqual(["Tutorial", "twin-basics", PASSING_TITLE, "Book", "content/drafts/broken", "Digital Twin Basics", "No genre recorded", "dt-overview", FAILING_TITLE]);
    expect(treeItem("Tutorial").textContent).toContain("1");
    expect(treeItem("Book").textContent).toContain("2");
    expect(treeItem(PASSING_TITLE).textContent).toContain("ch-staleness.md · 2d ago");
    expect(treeItem(PASSING_TITLE).getAttribute("title")).toBe(PASSING);
    expect(treeItem("Digital Twin Basics").textContent).toContain("signed");
    expect(treeItem(PASSING_TITLE).classList.contains("min-h-11")).toBe(false);
    expect(text()).not.toContain("gone");
    expectNoNumberedReference();
  });

  it("offers Topics under the Continue list, opening the corpus screen's topics table, and no Commands", async () => {
    const { router } = await landing();
    const topics = document.querySelector<HTMLAnchorElement>("[data-topics-link]")!;
    expect(topics.closest('[aria-labelledby="continue-title"]')).not.toBeNull();
    expect(document.querySelector("[data-all-commands]")).toBeNull();
    topics.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(router.currentRoute.value.path).toBe("/corpus/topics/table");
  });

  it("opens a book from its row", async () => {
    const { router } = await landing();
    const push = vi.spyOn(router, "push").mockResolvedValue(undefined);
    treeItem("Digital Twin Basics").click();
    expect(push).toHaveBeenCalledWith("/book/content/drafts/twin-basics");
  });

  it("folds and unfolds a genre with the arrow keys, and opens a draft with Enter", async () => {
    await landing();
    const genre = treeItem("Tutorial");
    genre.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
    await settle();
    expect(genre.getAttribute("aria-expanded")).toBe("false");
    expect(treeItem(PASSING_TITLE)).toBeUndefined();
    genre.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    await settle();
    expect(genre.getAttribute("aria-expanded")).toBe("true");
    genre.click();
    await settle();
    expect(genre.getAttribute("aria-expanded")).toBe("false");
    genre.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(genre.getAttribute("aria-expanded")).toBe("true");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    treeItem(PASSING_TITLE).dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain(`Open ${PASSING_TITLE}`);
    expect(document.querySelector('[role="dialog"]')?.textContent).not.toContain(PASSING);
  });

  it("routes the paper search's Enter to Corpus › Search with its text, or with none", async () => {
    const { router } = await landing();
    const box = document.querySelector<HTMLInputElement>('input[type="search"][aria-label^="Find a paper"]')!;
    box.value = "  twin state ";
    box.dispatchEvent(new Event("input"));
    box.form!.requestSubmit();
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe("/corpus/search?q=twin+state"));
    await router.push("/");
    await settle();
    document.querySelector<HTMLFormElement>('form[aria-label="Find a paper"]')!.requestSubmit();
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe("/corpus/search"));
  });

  it("opens a draft from Continue, binding it only when the person chooses to", async () => {
    const { fetcher, router } = await landing();
    treeItem(FAILING_TITLE).click();
    await settle();
    button("Agent").click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/drafts/dt-overview/survey"));
    const posted = (fetcher.mock.calls as unknown[][]).filter(([path]) => path === "/api/agent/scope");
    expect(posted).toHaveLength(1);
    expect(JSON.parse((posted[0]![1] as RequestInit).body as string)).toMatchObject({ draft: FAILING });
  });

  it("opens a draft read-only from Continue, and keeps the dialog open on a refused bind", async () => {
    const { fetcher, router } = await landing(1440, { scope: { status: 409, body: { detail: "This draft is open for writing in another tab" } } });
    treeItem(PASSING_TITLE).click();
    await settle();
    button("Agent").click();
    await settle();
    expect(document.querySelector('[role="dialog"] [role="alert"]')?.textContent).toContain("another tab");
    expect(router.currentRoute.value.path).toBe("/");
    button("Read").click();
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe("/drafts/twin-basics/ch-staleness?mode=read"));
    expect((fetcher.mock.calls as unknown[][]).filter(([path]) => path === "/api/agent/scope")).toHaveLength(1);
  });

  it("opens a draft from Continue in its editor, binding nothing", async () => {
    const { fetcher, router } = await landing();
    treeItem(PASSING_TITLE).click();
    await settle();
    button("Edit").click();
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe("/drafts/twin-basics/ch-staleness?mode=edit"));
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] [data-editor]")).not.toBeNull());
    expect((fetcher.mock.calls as unknown[][]).filter(([path]) => path === "/api/agent/scope")).toHaveLength(0);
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

describe("a genre named in the address", () => {
  it.each([1440, 375])("opens only that genre's group at %ipx", async (width) => {
    await landingAt(observer, width, {}, "/?genre=tutorial");
    expect(treeItem("Tutorial").getAttribute("aria-expanded")).toBe("true");
    expect(treeItem("Book").getAttribute("aria-expanded")).toBe("false");
    expect(treeItem("No genre recorded").getAttribute("aria-expanded")).toBe("false");
    expect(treeItem(PASSING_TITLE)).not.toBeUndefined();
  });

  it("opens the genre a later link names, folding the others", async () => {
    const { router } = await landing();
    expect(treeItem("No genre recorded").getAttribute("aria-expanded")).toBe("true");
    await router.push("/?genre=tutorial");
    await settle();
    expect(treeItem("Tutorial").getAttribute("aria-expanded")).toBe("true");
    expect(treeItem("No genre recorded").getAttribute("aria-expanded")).toBe("false");
    await router.push("/");
    await settle();
    expect(treeItem("No genre recorded").getAttribute("aria-expanded")).toBe("false");
  });

  it("opens every group as before when the genre has no drafts", async () => {
    await landingAt(observer, 1440, {}, "/?genre=thesis");
    expect(treeItem("Tutorial").getAttribute("aria-expanded")).toBe("true");
    expect(treeItem("No genre recorded").getAttribute("aria-expanded")).toBe("true");
  });
});

describe("at 900 to 1199px", () => {
  it("shows + New in place of the genre cards, opening the same sheet", async () => {
    await landing(1024);
    expect(document.querySelector("[data-genre]")).toBeNull();
    button("+ New").click();
    await settle();
    expect(document.querySelectorAll('[role="dialog"] [data-genre]')).toHaveLength(7);
  });
});

describe("a notice left for the landing", () => {
  it("is shown until dismissed, and once", async () => {
    stubLanding();
    const { router, pinia } = await landing();
    const shell = (await import("@/stores/shell")).useShellStore(pinia);
    shell.landingNotice = "notes.md is not a draft: it has no dossier. Start it from a card to create one.";
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent).toBe(shell.landingNotice);
    button("Dismiss").click();
    await settle();
    expect(document.querySelector('[role="alert"]')).toBeNull();
    shell.landingNotice = "again";
    await router.push("/corpus");
    await settle();
    expect(shell.landingNotice).toBeNull();
  });
});

describe("below 900px", () => {
  it("draws 44px rows with no second line, and opens only the newest draft's genre", async () => {
    await landing(375);
    expect(treeItem("Tutorial").getAttribute("aria-expanded")).toBe("true");
    expect(treeItem("No genre recorded").getAttribute("aria-expanded")).toBe("false");
    expect(treeItem(PASSING_TITLE).classList.contains("min-h-11")).toBe(true);
    expect(treeItem(PASSING_TITLE).textContent).not.toContain("ch-staleness.md");
  });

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

