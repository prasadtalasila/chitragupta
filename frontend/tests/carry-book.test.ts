import { afterEach, beforeEach, describe, expect, it } from "vitest";

import type { BookPanel } from "@/api/generated/draft/carry";
import { bookStageUrl } from "@/book/stageUrl";
import CarryBanner from "@/carry/CarryBanner.vue";
import { stateOf } from "@/carry/labels";
import { buffers } from "@/editor/buffers";

import { settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { bodies, CHAPTER, carried, plan, server, targets } from "./carry-data";
import { APPLY, button, dialog, find, input, PLAN, press, text } from "./carry-dialog-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  withToken();
  buffers.clear();
});
afterEach(unmountAll);

const BOOK = "content/drafts/twin-basics";
const MEMBER = "content/drafts/twin-basics/ch-staleness.md";
const SIBLING = "content/drafts/twin-basics/ch-sync.md";

function panel(fields: Partial<BookPanel> = {}): BookPanel {
  return {
    book: BOOK,
    chapters: [
      { draft: MEMBER, book: BOOK, unit: "ch-staleness", role: "target", state: "accepted", state_after: "stale: draft changed since accepted" },
      { draft: SIBLING, book: BOOK, unit: null, role: "source", state: "drafted", state_after: "drafted" },
      { draft: "content/drafts/twin-basics/ch-new.md", book: BOOK, unit: "ch-new", role: "source", state: null, state_after: null },
    ],
    registry: [["duplicate-label", "fig:loop is defined in two chapters"]],
    align: [{ unit: "ch-staleness", finding: "no #### heading in spec.md" }],
    spec: ["Digital Twin Life Cycle"],
    spec_added: false,
    left: [
      { text: "Re-accept ch-staleness", stage: "chapters", unit: "ch-staleness" },
      { text: "Sign the outline", stage: "outline", unit: null },
      { text: "Re-assemble the book", stage: "assemble", unit: null },
    ],
    ...fields,
  };
}

function bookTargets() {
  const found = targets();
  found.targets.push({ draft: MEMBER, genre: "textbook-chapter", language: "en-GB", headings: [], unwritten: [], book: BOOK, unit: "ch-staleness", state: "accepted" }, { draft: SIBLING, genre: null, language: null, headings: [], unwritten: [], book: BOOK, unit: "ch-sync", state: "stale: draft changed since accepted" });
  return found;
}

describe("the book helper and labels", () => {
  it("names each stage's stop on the Book screen, with the chapter when there is one", () => {
    expect(bookStageUrl("outline", BOOK)).toBe(`/book/${BOOK}?stop=outline`);
    expect(bookStageUrl("chapters", BOOK, "ch-staleness")).toBe(`/book/${BOOK}?stop=chapters&unit=ch-staleness`);
    expect(bookStageUrl("assemble", BOOK, null)).toBe(`/book/${BOOK}?stop=assemble`);
  });

  it("splits a state into its word and the reason after it", () => {
    expect(stateOf("accepted")).toEqual({ word: "accepted", why: "" });
    expect(stateOf("stale: draft changed: since accepted")).toEqual({ word: "stale", why: "draft changed: since accepted" });
  });
});

describe("book chapters in the target picker", () => {
  it("groups the chapters of a book after the plain drafts, each marked with its state", async () => {
    server({ "/api/draft/carry/targets": [{ body: bookTargets() }] });
    await dialog();
    const rows = [...document.querySelectorAll("[data-target-row], [data-book-group]")].map((row) => row.textContent!.replace(/\s+/g, " ").trim());
    expect(rows).toEqual([
      "dt-overview/staleness-chapter.md textbook-chapter en-GB shares figures/ with survey.md",
      "other-topic/notes.md",
      "Book · twin-basics 2 chapters",
      "twin-basics/ch-staleness.md textbook-chapter en-GB accepted",
      "twin-basics/ch-sync.md stale draft changed since accepted",
    ]);
    expect(find("[data-ineligible-group]").hasAttribute("open")).toBe(false);
  });

  it("says one chapter, and omits the group when there are no book chapters", async () => {
    const one = bookTargets();
    one.targets.pop();
    server({ "/api/draft/carry/targets": [{ body: one }] });
    await dialog();
    expect(text("[data-book-group]")).toBe("Book · twin-basics 1 chapter");
  });

  it("shows no disclosure when every draft can be a target", async () => {
    server({ "/api/draft/carry/targets": [{ body: targets({ ineligible: [] }) }] });
    await dialog();
    expect(document.querySelector("[data-ineligible-group]")).toBeNull();
    expect(document.querySelector("[data-book-group]")).toBeNull();
  });
});

describe("the Book panel on the review step", () => {
  async function review(books: BookPanel[], later: BookPanel[] = books) {
    const fetcher = server({ "/api/draft/carry/targets": [{ body: bookTargets() }], [PLAN]: [{ body: plan({ target: MEMBER, books }) }, { body: plan({ target: MEMBER, books: later }) }], [APPLY]: [{ body: carried({ target: MEMBER, books: later }) }], "/api/draft/figure": [{ body: "" }] });
    const opened = await dialog();
    find(`input[value="${MEMBER}"]`).click();
    await settle();
    await press("Next →");
    return { fetcher, ...opened };
  }

  it("shows each chapter's state change, the new findings and what is left, none of it blocking", async () => {
    await review([panel()]);
    expect(text('[data-review="book"] h3')).toBe("Book · twin-basics");
    expect([...document.querySelectorAll('[data-book="chapters"] li')].map((item) => item.textContent)).toEqual(["ch-staleness (target): accepted → stale: draft changed since accepted", "ch-sync.md (source): drafted", "ch-new (source): no state"]);
    expect(text('[data-book="registry"]')).toBe("Registry check (new findings only)duplicate-label: fig:loop is defined in two chapters");
    expect(text('[data-book="align"]')).toBe("Spec check (new findings only)ch-staleness: no #### heading in spec.md");
    expect(text('[data-book="spec"]')).toContain("“Digital Twin Life Cycle” is not declared in the chapter's outline.");
    expect(text('[data-book="spec"]')).toContain("The outline then needs your re-approval. The carry never signs it for you.");
    expect(document.querySelectorAll("[data-book-stage]")).toHaveLength(3);
    expect(button("Copy now").disabled).toBe(false);
  });

  it("says none new, and offers neither the spec tick nor any left-over", async () => {
    await review([panel({ registry: [], align: [], spec: [], left: [] })]);
    expect(text('[data-book="registry"]')).toContain("None new.");
    expect(text('[data-book="align"]')).toContain("None new.");
    expect(document.querySelector("[data-add-to-spec]")).toBeNull();
    expect(document.querySelector('[data-book="left"]')).toBeNull();
  });

  it("names every heading the outline lacks", async () => {
    await review([panel({ spec: ["One", "Two"] })]);
    expect(text('[data-book="spec"]')).toContain("“One”, “Two” are not declared in the chapter's outline.");
  });

  it("draws no panel when neither draft is in a book", async () => {
    await review([]);
    expect(document.querySelector('[data-review="book"]')).toBeNull();
  });

  it("sends add_to_spec on the plan and on Apply when the tick is on, and shows what the plan then says", async () => {
    const { fetcher } = await review([panel()], [panel({ spec_added: true, spec: ["Digital Twin Life Cycle"] })]);
    expect(bodies(fetcher, PLAN)[0]!.add_to_spec).toBeUndefined();
    input("[data-add-to-spec]").click();
    await settle();
    expect(bodies(fetcher, PLAN)[1]!.add_to_spec).toBe(true);
    expect(input("[data-add-to-spec]").checked).toBe(true);
    await press("Copy now");
    expect(bodies(fetcher, APPLY)[0]!.add_to_spec).toBe(true);
  });

  it("forgets the tick when the target is chosen again", async () => {
    const { fetcher } = await review([panel()]);
    input("[data-add-to-spec]").click();
    await settle();
    await press("← Back");
    await press("Next →");
    expect(bodies(fetcher, PLAN).at(-1)!.add_to_spec).toBeUndefined();
  });

  it("puts the tick back when its re-plan is refused, so Apply sends the plan shown", async () => {
    const refused = { status: 422, body: { verb: "draft carry", command: "c", version: "1", notes: [], refusal: { reason: "refused", message: "no.", exit_code: 1 } } };
    const fetcher = server({ "/api/draft/carry/targets": [{ body: bookTargets() }], [PLAN]: [{ body: plan({ books: [panel()] }) }, refused], [APPLY]: [{ body: carried() }], "/api/draft/figure": [{ body: "" }] });
    await dialog();
    await press("Next →");
    input("[data-add-to-spec]").click();
    await settle();
    expect(input("[data-add-to-spec]").checked).toBe(false);
    await press("Copy now");
    expect(bodies(fetcher, APPLY)[0]!.add_to_spec).toBeUndefined();
  });

  it("closes the dialog and opens the stage's Book screen from a left-over's button", async () => {
    const { open, router } = await review([panel()]);
    find('[data-stage="chapters"]').click();
    await settle();
    expect(open.value).toBe(false);
    expect(router.currentRoute.value.path).toBe(`/book/${BOOK}`);
    expect(router.currentRoute.value.query).toEqual({ stop: "chapters", unit: "ch-staleness" });
  });
});

describe("the Book panel's left-overs on the done step", () => {
  it("draws each left-over with its button, and sends it to the stage", async () => {
    const { router } = await mountWithApp(CarryBanner, { result: carried({ target: CHAPTER, books: [panel(), panel({ book: "content/drafts/other", left: [] })] }), blocked: null });
    expect(document.querySelectorAll("[data-book-left-for-you]")).toHaveLength(1);
    expect(plain("[data-book-left-for-you] h3")).toBe("Left for you · Book twin-basics");
    expect(parts("[data-book-left-for-you] li")).toEqual(["Open Chapters ▸ Re-accept ch-staleness", "Open Outline ▸ Sign the outline", "Open Assemble ▸ Re-assemble the book"]);
    document.querySelector<HTMLElement>('[data-stage="assemble"]')!.click();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ stop: "assemble" });
  });
});

function plain(selector: string): string {
  return document.querySelector(selector)!.textContent!.replace(/\s+/g, " ").trim();
}

function parts(selector: string): string[] {
  return [...document.querySelectorAll(selector)].map((item) => [...item.children].map((child) => child.textContent!.trim()).join(" "));
}
