import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useBookStore } from "@/stores/book";

import { assembleJob, assembly, BOOK, type BookPlan, JOB_ID, nextOf, withNext } from "./book-data";
import { assembleAt as mountAt, line, readyPipeline, RUNNING } from "./book-assemble-dom";
import { unmountAll, stubResizeObserver } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, text } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const assembleAt = (plan: BookPlan = {}, width = 1440) => mountAt(observer, plan, width);

describe("a run in progress", () => {
  it("is found again after a reload: its steps, what each does on failure, and Stop", async () => {
    await assembleAt({ pipeline: readyPipeline(), assembly: RUNNING, job: assembleJob() });
    const header = document.querySelector("[data-running]")!;
    expect(header.textContent).toContain("Assembling.");
    expect(header.textContent).toContain("Step 5 of 10 · started");
    const steps = [...document.querySelectorAll("[data-step]")].map((row) => [row.getAttribute("data-step"), row.getAttribute("data-state")]);
    expect(steps.slice(0, 6)).toEqual([["units", "ok"], ["registry", "warn"], ["back_matter", "ok"], ["fragments", "ok"], ["compose", "running"], ["gate", "pending"]]);
    expect(text()).toContain("stops on failure");
    expect(text()).toContain("reports only");
    expect(text()).toContain("[term] ch-vocabulary has no ## Glossary in scope.md");
    expect(document.querySelector("[data-before]")).toBeNull();
    expect(button("Assemble…")).toBeUndefined();
    expect(line()).toBeNull();
    expectNoNumberedReference();
  });

  it("stops the run on Stop, and says it is stopping", async () => {
    const { fetcher } = await assembleAt({ pipeline: readyPipeline(), assembly: RUNNING, job: assembleJob() });
    button("Stop").click();
    await vi.waitFor(() => expect(button("Stopping…")).toBeDefined());
    expect(button("Stopping…").disabled).toBe(true);
    expect(fetcher.mock.calls.some(([path]) => path === `/api/jobs/${JOB_ID}/cancel`)).toBe(true);
  });

  it("reads the pipeline again when the run ends, to show what it built", async () => {
    const plan: BookPlan = { pipeline: readyPipeline(), assembly: RUNNING, job: assembleJob() };
    const { fetcher } = await assembleAt(plan);
    const before = fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length;
    plan.assembly = assembly();
    plan.job = assembleJob({ state: "ended", outcome: "result", exit_code: 0 });
    await vi.waitFor(() => expect(document.querySelector("[data-done]")).not.toBeNull(), { timeout: 4000 });
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length).toBeGreaterThan(before);
    expect(document.querySelector("[data-running]")).toBeNull();
  });

  it("holds Assemble off for another book's run, and names it", async () => {
    await assembleAt({ pipeline: readyPipeline(), job: assembleJob({ subject: "content/drafts/other" }) });
    expect(button("Assemble…").disabled).toBe(true);
    expect(line()!.querySelector("[data-why]")!.textContent).toBe("Another book is being assembled: content/drafts/other.");
    expect(document.querySelector("[data-running]")).toBeNull();
  });

  it("names another book's run beside Assemble again too", async () => {
    const built = withNext(readyPipeline(), "assemble", nextOf("built", "the book is built.", "read"));
    await assembleAt({ pipeline: built, assembly: assembly(), job: assembleJob({ subject: "content/drafts/other" }) });
    expect(button("Assemble again").disabled).toBe(true);
    expect(document.querySelectorAll("[data-why]")).toHaveLength(1);
  });

  it("has no line while the core says a run is under way elsewhere", async () => {
    await assembleAt({ pipeline: withNext(readyPipeline(), "assemble", null), assembly: RUNNING });
    expect(line()).toBeNull();
    expect(document.querySelector("[data-stopped]")!.textContent!.trim()).toBe("An assembly of this book is under way in a terminal.");
    expect(button("Assemble…")).toBeDefined();
  });

  it("asks again while a run is under way in a terminal, and shows what it built when it ends", async () => {
    const plan: BookPlan = { pipeline: withNext(readyPipeline(), "assemble", null), assembly: RUNNING };
    const { fetcher } = await assembleAt(plan);
    expect(button("Assemble…").disabled).toBe(true);
    const asked = () => fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length;
    const before = asked();
    plan.pipeline = withNext(readyPipeline(), "assemble", nextOf("built", "the book is built.", "read"));
    plan.assembly = assembly();
    await vi.waitFor(() => expect(document.querySelector("[data-done]")).not.toBeNull(), { timeout: 9000 });
    expect(asked()).toBe(before + 1);
    expect(line()!.textContent).toContain("the book is built.");
    expect(button("Assemble again").disabled).toBe(false);
  }, 15_000);

  it("says the server is not answering when it cannot ask for the job", async () => {
    await assembleAt({ pipeline: readyPipeline(), job: "offline" });
    expect(document.querySelector("[data-assemble-offline]")?.textContent).toContain("The server is not answering");
  });
});

describe("a run that ended", () => {
  it("lists what it built by name, relative to the book, with its size and time", async () => {
    await assembleAt({ pipeline: readyPipeline(), assembly: assembly() });
    expect(document.querySelector("[data-done]")!.textContent).toContain("Assembled at");
    expect(document.querySelector("[data-done]")!.textContent).toContain("312 pages");
    expect(document.querySelector("[data-done]")!.textContent).toContain("9 steps, 1 not run");
    const groups = [...document.querySelectorAll("[data-group]")].map((group) => group.getAttribute("data-group"));
    expect(groups).toEqual(["The book as a PDF", "One PDF per chapter, appendix and preface", "Chapter Markdown and Word", "The book as LaTeX and Markdown", "Chapter fragments"]);
    const files = document.querySelector("[data-files]")!.textContent!;
    for (const name of ["book.pdf", "pdf/01-ch-vocabulary.pdf", "formats/ch-vocabulary.docx", "book.tex", "4.1 MB"]) expect(files).toContain(name);
    expect(files).not.toContain("content/");
    expect(files).not.toContain("/tmp");
  });

  it("prints what the run checked in the paper, one line a step, with its findings under it", async () => {
    await assembleAt({ pipeline: readyPipeline(), assembly: assembly() });
    const result = document.querySelector("[data-book-result]")!;
    expect(result.textContent).toContain("What the assembly found");
    expect(result.textContent).toContain("✔ Gate on book.tex: 0 citations, 0 unknown");
    expect(result.textContent).toContain("⚠ Registry check: 2 finding(s)");
    expect(result.textContent).toContain("[claim] the same claim is made in two chapters");
  });

  it("offers another run, and reaches the single steps the old buttons held", async () => {
    await assembleAt({ pipeline: withNext(readyPipeline(), "assemble", nextOf("built", "the book is built.", "read")), assembly: assembly() });
    expect(button("Assemble again").disabled).toBe(false);
    expect(document.querySelector("details:not([data-book-union]) summary")?.textContent).toBe("Single steps");
    expect([...document.querySelectorAll("[data-run]")].map((found) => found.textContent)).toEqual(["Build", "Build the back matter", "Build the index", "Check", "Excerpt"]);
  });

  it("asks of the assembled book whether every paper the chapters cite reached it", async () => {
    const { fetcher } = await assembleAt({ pipeline: readyPipeline(), assembly: assembly() });
    const answered = fetcher.getMockImplementation()!;
    const tex = "content/rendered/twin-basics/book.tex";
    const union = { notice: "n", aid: "union", verb: "review union", draft: tex, command: "c", version: "9", units_checked: [], units_unchecked: [], units_omitted: [], includes_outside_units: [], includes_unresolved: [], citekeys_outside_units: 0, appeared_determinable: true, findings: [], written: { md: "content/review/twin-basics/book.union.md" }, notes: [] };
    fetcher.mockImplementation((path) => {
      if (path === "/api/review/union/write") return Promise.resolve(new Response(JSON.stringify(union)));
      return path.startsWith("/api/output?") ? Promise.resolve(new Response("# Union\n\nNothing was dropped.")) : answered(path);
    });
    const box = document.querySelector("[data-book-union]")!;
    expect(box.querySelector("summary")!.textContent).toBe("Did every paper the chapters cite reach the book?");
    expect(box.querySelectorAll("input, select")).toHaveLength(0);
    button("Check the book").click();
    await vi.waitFor(() => expect(box.textContent).toContain("Nothing was dropped."));
    const [, init] = (fetcher.mock.calls as unknown as [string, RequestInit][]).find(([path]) => path === "/api/review/union/write")!;
    expect(JSON.parse(String(init.body))).toEqual({ draft: tex, formats: "md" });
  });

  it("asks it of no book whose LaTeX is not there", async () => {
    await assembleAt({ pipeline: readyPipeline(), assembly: assembly({ files: [] }) });
    expect(document.querySelector("[data-done]")).not.toBeNull();
    expect(document.querySelector("[data-book-union]")).toBeNull();
  });

  it("says where a run stopped, and links the stage that fixes it", async () => {
    const stopped = assembly({ state: "blocked", ended: "2026-12-17T21:41:04+00:00", stopped_at: { step: "units", message: "1 chapter(s) are not accepted.", stage: "chapters" }, files: [], pdf: null }, { units: "failed", registry: "pending", scans: "pending" }, { units: ["Chapter not accepted: Vocabulary (ch-vocabulary): drafted"] });
    const next = nextOf("run-failed", "fix what stopped step 1, then assemble again.", "chapters");
    await assembleAt({ pipeline: withNext(readyPipeline(), "assemble", next), assembly: stopped });
    const box = document.querySelector("[data-stopped]")!;
    expect(box.textContent).toContain("Stopped at step 1. 1 chapter(s) are not accepted.");
    expect(box.querySelector("a")).toBeNull();
    expect(line()!.querySelector("a")!.getAttribute("href")).toBe(`#/book/${BOOK}?stop=chapters`);
    expect(line()!.querySelector("a")!.textContent).toBe("Fix it on Chapters ▸");
    expect(button("Assemble…").disabled).toBe(false);
    expect(text()).toContain("Chapter not accepted: Vocabulary (ch-vocabulary): drafted");
    expect(document.querySelector("[data-files]")).toBeNull();
    expect(document.querySelector("[data-before]")).not.toBeNull();
    expect(document.querySelector("[data-book-result]")!.textContent).toContain("✗ Outline signed, every chapter accepted");
  });

  it("offers another run where no stage fixes the stop", async () => {
    const stopped = assembly({ state: "failed", stopped_at: { step: "pdf", message: "lualatex stopped (book.log has the whole error).", stage: null }, pdf: null }, { pdf: "failed", split: "pending", formats: "pending" });
    const next = nextOf("run-failed", "fix what stopped step 7, then assemble again.", "assemble");
    await assembleAt({ pipeline: withNext(readyPipeline(), "assemble", next), assembly: stopped });
    expect(line()!.querySelector("[data-assemble-start]")!.textContent).toBe("Assemble…");
    expect(document.querySelector("[data-stopped]")!.textContent).toContain("Stopped at step 7. lualatex stopped");
    expect(document.querySelector("[data-stopped] a")).toBeNull();
  });

  it.each([
    ["interrupted", "was stopped"],
    ["running", "was cut off"],
  ] as const)("says a run that was %s did not finish", async (state, said) => {
    await assembleAt({ pipeline: readyPipeline(), assembly: assembly({ state, ended: null }) });
    const box = document.querySelector("[data-stopped]")!;
    expect(box.textContent).toContain(`The last assembly ${said}`);
    expect(box.querySelector("a")).toBeNull();
  });

  it("is idle, with the checks and no earlier run, when nothing has been assembled", async () => {
    await assembleAt({ pipeline: readyPipeline() });
    expect(document.querySelector("[data-done], [data-stopped], [data-running]")).toBeNull();
    expect(button("Assemble…").disabled).toBe(false);
  });
});

describe("the stage in the narrow layout and when the book changes", () => {
  it("opens the same page in the bottom sheet at 375px", async () => {
    const { router } = await assembleAt({ pipeline: readyPipeline(), assembly: assembly() }, 375);
    await router.replace({ path: `/book/${BOOK}`, query: { stop: "outline" } });
    await settle();
    await router.replace({ path: `/book/${BOOK}`, query: { stop: "assemble" } });
    await vi.dynamicImportSettled();
    await settle();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector('[role="dialog"] [data-assemble]')).not.toBeNull();
    expect(document.querySelector('[role="dialog"] [data-done]')).not.toBeNull();
  });

  it("looks for the lane's job again for another book, whose pipeline was read before", async () => {
    const { router, fetcher, pinia } = await assembleAt({ pipeline: readyPipeline() });
    useBookStore(pinia).books["content/drafts/other"] = { state: "ready", pipeline: readyPipeline({ book: "content/drafts/other" }), problem: null };
    const asked = () => fetcher.mock.calls.filter(([path]) => path === "/api/jobs/current?lane=assemble").length;
    const before = asked();
    await router.replace({ path: "/book/content/drafts/other", query: { stop: "assemble" } });
    await settle();
    await vi.waitFor(() => expect(asked()).toBe(before + 1));
  });
});
