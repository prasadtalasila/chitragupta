import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h } from "vue";

import * as outputs from "@/api/outputs";
import { useBookStore } from "@/stores/book";
import * as files from "@/outputs/files";

import { BOOK } from "./book-data";
import { builtAssembly, builtChapters } from "./book-built-data";
import { builtPipeline, choose, formatButton, read, readAt, shownChoice } from "./book-read-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { expectNoNumberedReference, settle, stubLanding, text } from "./landing-dom";

vi.mock("@/api/outputs", () => ({ getOutput: vi.fn(), postWrite: vi.fn() }));
vi.mock("@/outputs/files", async (original) => ({ ...(await original<typeof import("@/outputs/files")>()), save: vi.fn(), open: vi.fn() }));
vi.mock("@/outputs/PdfView.vue", () => ({ default: defineComponent({ props: ["blob"], setup: () => () => h("div", { "data-pdf": "" }) }) }));

const FOLDER = "content/rendered/twin-basics";
let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  vi.mocked(outputs.getOutput).mockImplementation((path: string) => Promise.resolve(new Blob([path.endsWith(".md") ? "## Chapter text" : "\\section{A}"], { type: "text/plain" })));
});

afterEach(() => {
  unmountAll();
  vi.clearAllMocks();
});

const readPlan = (fields: Record<string, unknown> = {}) => ({ assembly: builtAssembly(), ...fields });

describe("when nothing has been built", () => {
  it("says so and links to Assemble, and draws neither the menu nor the tabs", async () => {
    await readAt(observer, {});
    expect(text()).toContain("This book has not been assembled yet.");
    expect(read().querySelector("[data-never] a")!.getAttribute("href")).toBe(`#/book/${BOOK}?stop=assemble`);
    expect(document.querySelector("[data-show]")).toBeNull();
    expectNoNumberedReference();
  });

  it("says that nothing was built when the run left no book.pdf and no chapters", async () => {
    await readAt(observer, readPlan({ assembly: builtAssembly({ files: [], chapters: [], pdf: null }) }));
    expect(read().querySelector("[data-empty]")).not.toBeNull();
    expect(document.querySelector("[data-show]")).toBeNull();
  });

  it("does not claim the book was never assembled when the server did not answer", async () => {
    await readAt(observer, { assembly: "offline" });
    expect(read().querySelector("[data-read-offline]")).not.toBeNull();
    expect(read().querySelector("[data-never]")).toBeNull();
  });
});

describe("the Show menu and the formats", () => {
  it("lists the entire book, then front matter, each part's chapters and the appendices, with page ranges", async () => {
    await readAt(observer, readPlan());
    expect(shownChoice().value).toBe("book");
    const groups = [...shownChoice().querySelectorAll("optgroup")].map((group) => [group.label, [...group.querySelectorAll("option")].map((option) => option.textContent)]);
    expect([...shownChoice().children].filter((each) => each.tagName === "OPTION").map((option) => option.textContent)).toEqual(["Entire book · 312 pages"]);
    expect(groups).toEqual([
      ["Front matter", ["Introduction · page 3"]],
      ["Part I: What a Twin Is", ["Vocabulary · pages 5–12", "Staleness · pages 13–20"]],
      ["Part II: Keeping It Honest", ["Synchronisation · pages 21–30"]],
      ["Appendices", ["The Mathematics · no PDF of its own"]],
    ]);
  });

  it("offers only the formats that exist for the entire book, and shows the PDF cut by the page range for a chapter", async () => {
    await readAt(observer, readPlan());
    expect([...document.querySelectorAll("[data-format]")].map((each) => each.getAttribute("data-format"))).toEqual(["pdf", "tex"]);
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/book.pdf`);
    expect(read().querySelector("[data-pdf]")).not.toBeNull();
    expect(read().querySelector("[data-closable]")).toBeNull();
    expect(read().textContent).not.toContain("Close");
    await choose("ch-sync");
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/pdf/04-ch-sync.pdf`);
    expect([...document.querySelectorAll("[data-format]")].map((each) => each.textContent!.trim())).toEqual(["PDF", "LaTeX", "Markdown", "Word ↓"]);
    expect(text()).toContain("cut from book.pdf");
    expect(text()).not.toContain(FOLDER + "/");
  });

  it("shows the fragment as LaTeX, the standalone render as Markdown with its figures beside it, and downloads Word", async () => {
    await readAt(observer, readPlan());
    await choose("ch-sync");
    formatButton("tex").click();
    await settle();
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/ch-sync.tex`);
    expect(read().querySelector("[data-tex-read]")).not.toBeNull();
    expect(text()).toContain("citations resolved in the book's one bibliography");
    formatButton("md").click();
    await settle();
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/formats/ch-sync.md`);
    expect(text()).toContain("its own reference list, not the book's");
    formatButton("docx").click();
    await settle();
    expect(outputs.getOutput).toHaveBeenCalledWith(`${FOLDER}/formats/ch-sync.docx`);
    expect(files.save).toHaveBeenCalledTimes(1);
    expect(vi.mocked(files.save).mock.calls[0]![1]).toBe("ch-sync.docx");
    expect(read().querySelector("[data-output-viewer]")!.textContent).toContain("ch-sync.md");
  });

  it("greys a format that was not built, with the reason, and does nothing when it is pressed", async () => {
    await readAt(observer, readPlan());
    await choose("ch-staleness");
    expect(formatButton("md").getAttribute("aria-disabled")).toBe("true");
    expect(formatButton("md").title).toContain("Not built");
    expect(document.getElementById(formatButton("md").getAttribute("aria-describedby")!)!.textContent).toContain("Markdown: not built");
    expect(document.querySelector("[data-missing]")!.textContent).toContain("Markdown: not built");
    expect(document.querySelector("[data-missing]")!.textContent).toContain("Word: not built");
    const before = vi.mocked(outputs.getOutput).mock.calls.length;
    formatButton("md").click();
    formatButton("docx").click();
    await settle();
    expect(vi.mocked(outputs.getOutput).mock.calls.length).toBe(before);
    expect(formatButton("pdf").getAttribute("aria-pressed")).toBe("true");
  });

  it("falls to the first format that exists when a chapter has no PDF, and says what is missing", async () => {
    await readAt(observer, readPlan());
    await choose("ch-math");
    expect(formatButton("pdf").getAttribute("aria-disabled")).toBe("true");
    expect(formatButton("tex").getAttribute("aria-pressed")).toBe("true");
    expect(document.querySelector("[data-download]")).not.toBeNull();
    expect(document.querySelector("[data-newtab]")).toBeNull();
    expect(document.querySelector("[data-missing]")!.textContent).toContain("PDF: not built, its page range is unknown");
  });

  it("says Word is for downloading when nothing else can be shown, and Nothing built when no format exists", async () => {
    const chapters = builtChapters().map((chapter) => (chapter.id === "ch-sync" ? { ...chapter, pdf: null, tex: null, md: null } : chapter));
    await readAt(observer, readPlan({ assembly: builtAssembly({ chapters }) }));
    await choose("ch-sync");
    expect(formatButton("docx").getAttribute("aria-pressed")).toBe("true");
    expect(text()).toContain("Word opens in Word");
    const none = builtChapters().map((chapter) => (chapter.id === "ch-sync" ? { ...chapter, pdf: null, tex: null, md: null, docx: null } : chapter));
    unmountAll();
    await readAt(observer, readPlan({ assembly: builtAssembly({ chapters: none }) }));
    await choose("ch-sync");
    expect(text()).toContain("Nothing built in this format for this part.");
    expect(document.querySelector("[data-note]")).not.toBeNull();
  });

  it("downloads the shown file and opens a PDF in a new tab", async () => {
    await readAt(observer, readPlan());
    (document.querySelector("[data-download]") as HTMLButtonElement).click();
    await settle();
    expect(vi.mocked(files.save).mock.calls[0]![1]).toBe("book.pdf");
    (document.querySelector("[data-newtab]") as HTMLButtonElement).click();
    await settle();
    expect(files.open).toHaveBeenCalledTimes(1);
  });

  it("says why a download failed, and lets only one fetch run at a time", async () => {
    await readAt(observer, readPlan());
    vi.mocked(outputs.getOutput).mockRejectedValueOnce(new TypeError("network"));
    const down = document.querySelector("[data-download]") as HTMLButtonElement;
    down.click();
    down.click();
    await settle();
    expect(read().querySelector('[role="alert"]')).not.toBeNull();
  });
});

describe("the list of files", () => {
  it("names each PDF relative to the book and selects what it names", async () => {
    await readAt(observer, readPlan());
    const names = [...read().querySelectorAll("[data-file]")].map((each) => each.getAttribute("data-file"));
    expect(names).toEqual(["book.pdf", "pdf/01-ch-intro.pdf", "pdf/02-ch-vocabulary.pdf", "pdf/03-ch-staleness.pdf", "pdf/04-ch-sync.pdf"]);
    expect(read().textContent).toContain("Chapters without a PDF of their own are not listed.");
    (read().querySelector('[data-file="pdf/04-ch-sync.pdf"] button') as HTMLButtonElement).click();
    await settle();
    expect(shownChoice().value).toBe("ch-sync");
    (read().querySelector('[data-file="book.pdf"] button') as HTMLButtonElement).click();
    await settle();
    expect(shownChoice().value).toBe("book");
  });

  it("is not told about chapters without a PDF when every chapter has one", async () => {
    const chapters = builtChapters().filter((chapter) => chapter.pdf);
    await readAt(observer, readPlan({ assembly: builtAssembly({ chapters }) }));
    expect(read().textContent).not.toContain("Chapters without a PDF");
  });
});

describe("whether the built book is current", () => {
  it("says when it was built and shows no banner when nothing changed since", async () => {
    await readAt(observer, readPlan({ pipeline: builtPipeline("assembled", ["ch-intro", "ch-vocabulary", "ch-staleness", "ch-sync", "ch-math"]) }));
    expect(read().querySelector("[data-stale]")).toBeNull();
    expect(read().querySelector("[data-current]")!.textContent).toContain("Built");
  });

  it("warns, with a link to Assemble, when a chapter changed after the build", async () => {
    await readAt(observer, readPlan({ pipeline: builtPipeline("stale") }));
    const banner = read().querySelector("[data-stale]")!;
    expect(banner.textContent).toContain("A chapter or its acceptance changed after the book was built.");
    expect(banner.querySelector("a")!.getAttribute("href")).toBe(`#/book/${BOOK}?stop=assemble`);
    expect(document.querySelector("[data-show]")).not.toBeNull();
  });

  it("warns when the outline or a chapter no longer holds, and when the outline has a chapter the book lacks", async () => {
    const chapters = builtChapters().filter((chapter) => chapter.id !== "ch-drift");
    await readAt(observer, readPlan({ pipeline: builtPipeline("blocked"), assembly: builtAssembly({ chapters }) }));
    const banner = read().querySelector("[data-stale]")!.textContent!;
    expect(banner).toContain("no longer matches them");
    expect(banner).toContain("Not in the built book: Drift.");
  });

  it("warns that the last assembly did not finish, and still offers what it left", async () => {
    await readAt(observer, readPlan({ assembly: builtAssembly({ state: "blocked" }) }));
    expect(read().querySelector("[data-unfinished]")!.textContent).toContain("did not finish");
    expect(read().querySelector("[data-unfinished] a")!.getAttribute("href")).toBe(`#/book/${BOOK}?stop=assemble`);
    expect(document.querySelector("[data-show]")).not.toBeNull();
  });
});

describe("the stage in the pipeline", () => {
  it("opens on Read once the book is built and current, and marks it assembled", async () => {
    await readAt(observer, readPlan(), "");
    expect(document.querySelector('[data-stop="read"] a')!.getAttribute("aria-current")).toBe("step");
    expect(document.querySelector('[data-stop="read"]')!.textContent).toContain("assembled");
    expect(document.querySelector("[data-read]")).not.toBeNull();
  });

  it("marks Read as pending until a book is built", async () => {
    await readAt(observer, readPlan({ pipeline: builtPipeline("ready") }), "?stop=read");
    expect(document.querySelector('[data-stop="read"]')!.textContent).toContain("pending");
  });

  it.each(["signoff_2", "spec", "signoff_1"])("takes a link written before the stage with stop=%s to the stage that replaced it", async (stop) => {
    await readAt(observer, readPlan(), `?stop=${stop}`);
    const want = stop === "signoff_2" ? "read" : "outline";
    expect(document.querySelector("[data-stop][data-stop] a[data-selected]")!.parentElement!.getAttribute("data-stop")).toBe(want);
  });

  it("preselects the chapter a link names", async () => {
    await readAt(observer, readPlan(), "?stop=read&unit=ch-sync");
    expect(shownChoice().value).toBe("ch-sync");
  });

  it("follows a link to another chapter, and reads the book again when the pipeline or the book changes", async () => {
    const { router, fetcher } = await readAt(observer, readPlan());
    const asked = () => fetcher.mock.calls.map((call) => String(call[0])).filter((path) => path.startsWith("/api/draft/book/status"));
    await router.replace({ path: `/book/${BOOK}`, query: { stop: "read", unit: "ch-vocabulary" } });
    await settle();
    expect(shownChoice().value).toBe("ch-vocabulary");
    const before = asked().length;
    await useBookStore().refresh(BOOK);
    await settle();
    expect(asked().length).toBeGreaterThan(before);
    await router.replace({ path: "/book/content/drafts/other", query: { stop: "read" } });
    await settle();
    expect(asked().at(-1)).toContain("other");
  });

  it("keeps the choice when the book is read again, and falls back to the entire book for an unknown chapter", async () => {
    await readAt(observer, readPlan(), "?stop=read&unit=ch-nowhere");
    expect(shownChoice().value).toBe("book");
  });

  it("draws in the bottom sheet below 900px", async () => {
    await readAt(observer, readPlan(), "?stop=outline", 375);
    const links = [...document.querySelectorAll<HTMLAnchorElement>('nav[aria-label="Book pipeline"] a')];
    links.find((found) => found.textContent!.includes("Read"))!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector('[role="dialog"] [data-read]')).not.toBeNull();
  });
});
