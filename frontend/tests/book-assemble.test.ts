import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useAssembleStore } from "@/stores/assemble";

import { assembly, BOOK, type BookPlan, nextOf, pipeline, show, withNext } from "./book-data";
import { assembleAt as mountAt, dialog, field, line, posted, readyPipeline, typeInto } from "./book-assemble-dom";
import { unmountAll, stubResizeObserver } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, text } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const assembleAt = (plan: BookPlan = {}, width = 1440) => mountAt(observer, plan, width);

describe("before assembling", () => {
  it("states what must hold, each with the stage that fixes it, and keeps Assemble off while the line says what comes first", async () => {
    await assembleAt();
    const rows = [...document.querySelectorAll("[data-check]")];
    expect(rows.map((row) => [row.getAttribute("data-check"), row.getAttribute("data-ok")])).toEqual([
      ["outline", "false"],
      ["chapters", "false"],
      ["author", "true"],
    ]);
    expect(text()).toContain("Changed since sign-off: ch-staleness.");
    expect(text()).toContain("1 of 2: Vocabulary is unwritten");
    const links = [...document.querySelectorAll<HTMLAnchorElement>("[data-before] a")].map((found) => [found.textContent!.trim(), found.getAttribute("href")]);
    expect(links).toEqual([["Chapters ▸", `#/book/${BOOK}?stop=chapters`]]);
    expect(line()!.textContent).toContain("Next: sign the outline before assembling.");
    expect(line()!.querySelector("a")!.getAttribute("href")).toBe(`#/book/${BOOK}?stop=outline`);
    expect(button("Assemble…").disabled).toBe(true);
    expect(document.querySelector("[data-why]")).toBeNull();
    expect(document.querySelector("[data-assemble] [data-detail]")).toBeNull();
    expect(text()).not.toContain("Waits for a signed outline");
    expect(text()).toContain("It writes no prose and changes no chapter.");
    expectNoNumberedReference();
  });

  it("leaves the chapters to the line when they come first", async () => {
    const next = nextOf("accept-first", "accept every chapter before assembling; 1 Vocabulary is not written yet.", "chapters", { chapter: "ch-vocabulary" });
    await assembleAt({ pipeline: withNext(pipeline(), "assemble", next) });
    expect([...document.querySelectorAll("[data-before] a")].map((found) => found.textContent!.trim())).toEqual(["Outline ▸"]);
    expect(line()!.querySelector("a")!.textContent!.trim()).toBe("Chapters ▸");
  });

  it.each([
    ["assemble", "assemble the book."],
    ["run-unfinished", "the last run did not finish; assemble again."],
    ["out-of-date", "assemble again; the built book is out of date."],
  ] as const)("offers the dialog once, on the line, for %s", async (rule, said) => {
    await assembleAt({ pipeline: withNext(readyPipeline(), "assemble", nextOf(rule, said, "assemble")), assembly: rule === "assemble" ? null : assembly() });
    expect(line()!.textContent).toContain(`Next: ${said}`);
    expect(document.querySelectorAll("[data-assemble-start]")).toHaveLength(1);
    line()!.querySelector<HTMLElement>("[data-assemble-start]")!.click();
    await settle();
    expect(dialog()).not.toBeNull();
  });

  it("leads to Read once the book is built, and can assemble again", async () => {
    await assembleAt({ pipeline: withNext(readyPipeline(), "assemble", nextOf("built", "the book is built.", "read")), assembly: assembly() });
    expect(line()!.querySelector("a")!.getAttribute("href")).toBe(`#/book/${BOOK}?stop=read`);
    button("Assemble again").click();
    await settle();
    expect(dialog()).not.toBeNull();
  });

  it("keeps Assemble available when only the author is missing, and the dialog asks for one", async () => {
    const { fetcher } = await assembleAt({ pipeline: readyPipeline(), show: show({ author: null }) });
    expect(document.querySelector('[data-check="author"]')?.getAttribute("data-ok")).toBe("false");
    expect(document.querySelector("[data-why]")).toBeNull();
    button("Assemble…").click();
    await settle();
    expect(field("author").value).toBe("");
    expect((dialog().querySelector("[data-assemble-confirm]") as HTMLButtonElement).disabled).toBe(true);
    await typeInto(field("author"), "  Guest Author ");
    (dialog().querySelector("[data-assemble-confirm]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(posted(fetcher)).toHaveLength(1));
    expect(posted(fetcher)[0]).toEqual({ book: BOOK, author: "Guest Author", pdf: true, style: false, verbatim: false, confirmed: true });
  });

  it("draws the checks of an outline that does not parse, and keeps Assemble off", async () => {
    await assembleAt({ pipeline: pipeline({ title: null, spec: null, units: null }) });
    expect([...document.querySelectorAll("[data-check]")].map((row) => row.getAttribute("data-ok"))).toEqual(["false", "false", "true"]);
    expect(text()).toContain("The outline does not parse.");
    expect(button("Assemble…").disabled).toBe(true);
  });

  it("takes the author from the outline when the outline has none to read", async () => {
    await assembleAt({ pipeline: readyPipeline(), show: 500 });
    expect(document.querySelector('[data-check="author"]')?.getAttribute("data-ok")).toBe("false");
  });
});

describe("the start dialog", () => {
  it("sends nothing until Assemble, fills the author from the outline, and starts again from it each time it opens", async () => {
    const { fetcher } = await assembleAt({ pipeline: readyPipeline() });
    button("Assemble…").click();
    await settle();
    expect(dialog().textContent).toContain("Assemble Digital Twin Basics");
    expect(field("author").value).toBe("A. Author");
    expect([field("pdf").checked, field("style").checked, field("verbatim").checked]).toEqual([true, false, false]);
    field("style").click();
    await typeInto(field("author"), "Someone Else");
    (dialog().querySelector("[data-cancel]") as HTMLButtonElement).click();
    await settle();
    expect(posted(fetcher)).toEqual([]);
    button("Assemble…").click();
    await settle();
    expect([field("author").value, field("style").checked]).toEqual(["A. Author", false]);
  });

  it("sends the options as ticked, and the author only when it differs from the outline's", async () => {
    const { fetcher } = await assembleAt({ pipeline: readyPipeline() });
    button("Assemble…").click();
    await settle();
    field("pdf").click();
    field("style").click();
    field("verbatim").click();
    (dialog().querySelector("[data-assemble-confirm]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(posted(fetcher)).toHaveLength(1));
    expect(posted(fetcher)[0]).toEqual({ book: BOOK, pdf: false, style: true, verbatim: true, confirmed: true });
    await settle();
    expect(document.querySelector("[data-assemble-dialog]")).toBeNull();
  });

  it("shows the run that started, with Starting… until the run's own file is read", async () => {
    const old = assembly({ started: "2026-12-17T20:00:00+00:00" });
    const { fetcher } = await assembleAt({ pipeline: readyPipeline(), assembly: old });
    expect(text()).toContain("Assembled");
    button("Assemble…").click();
    await settle();
    (dialog().querySelector("[data-assemble-confirm]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(posted(fetcher)).toHaveLength(1));
    await vi.waitFor(() => expect(document.querySelector("[data-running]")).not.toBeNull());
    expect(document.querySelector("[data-running]")!.textContent).toContain("Starting…");
    expect(document.querySelector("[data-steps]")).toBeNull();
    expect(useAssembleStore().running).toBe(true);
  });

  it("says a refusal and leaves the page as it was", async () => {
    await assembleAt({ pipeline: readyPipeline(), start: 409 });
    button("Assemble…").click();
    await settle();
    (dialog().querySelector("[data-assemble-confirm]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-assemble-notice]")).not.toBeNull());
    expect(document.querySelector("[data-assemble-notice]")!.textContent).toBe("An assembly is already running in this webapp.");
    expect(document.querySelector("[data-running]")).toBeNull();
  });
});
