import { describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";

import { answer, OVERVIEW, searchAnswer } from "./corpus-data";
import { hits, searched, split, submit, typeQuery } from "./outline-dom";
import { asked, FIRST, HIT_ROWS, outlineServer, sent, SURVEY } from "./outline-data";
import { settle } from "./paper-dom";
import { stepsEntry } from "./steps-data";

const LOG = "/api/draft/retrieve/search/log";
const EVIDENCE_LOG = "/api/draft/retrieve/evidence/log";

function record(on = true): void {
  const box = document.querySelector<HTMLInputElement>("[data-record-search]")!;
  box.checked = on;
  box.dispatchEvent(new Event("change"));
}

function option(id: string, value: string): void {
  const field = document.querySelector<HTMLInputElement>(`#retrieval-${id}`)!;
  field.value = value;
  field.dispatchEvent(new Event(field.tagName === "SELECT" ? "change" : "input"));
}

async function confirm(): Promise<void> {
  await vi.waitFor(() => expect(document.querySelector("[data-confirm-write] [data-confirm-go]:not([disabled])")).not.toBeNull());
  document.querySelector<HTMLButtonElement>("[data-confirm-go]")!.click();
}

describe("a search in the dossier's log", () => {
  it("records a search in the dossier's log only when ticked", async () => {
    const fetcher = outlineServer();
    const { changed } = await searched();
    expect(document.querySelector<HTMLInputElement>("[data-record-search]")!.checked).toBe(false);
    expect(document.querySelector("[data-record-search]")!.closest("label")!.textContent!.trim()).toBe("Record this search in the dossier's log");
    expect(sent(fetcher, LOG)).toEqual([]);
    expect(changed).not.toHaveBeenCalled();
    record();
    typeQuery("asset models");
    submit();
    await confirm();
    await vi.waitFor(() => expect(sent(fetcher, LOG)).toEqual([{ query: "asset models", log: SURVEY, unit: "passage", expect: "c".repeat(64) }]));
    await vi.waitFor(() => expect(document.querySelector("#retrieval-title")!.textContent).toContain("1 paragraph"));
    expect(hits()[0]!.dataset.citekey).toBe(OVERVIEW);
    expect(hits()[0]!.querySelector("[data-pick]")!.getAttribute("aria-disabled")).toBeNull();
    expect(changed).toHaveBeenCalledTimes(1);
    expect(useLayoutStore().consoleShown).toBe(false);
    record(false);
    submit();
    await vi.waitFor(() => expect(hits()).toHaveLength(3));
    expect(sent(fetcher, LOG)).toHaveLength(1);
  });

  it("keeps the results and writes nothing when the person cancels", async () => {
    const fetcher = outlineServer();
    const { changed } = await searched();
    record();
    submit();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write]")).not.toBeNull());
    document.querySelector<HTMLButtonElement>("[data-confirm-cancel]")!.click();
    await settle();
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write]")).not.toBeNull());
    document.querySelector<HTMLButtonElement>("[data-confirm-cancel]")!.click();
    await settle();
    expect(hits()).toHaveLength(3);
    expect(document.querySelector("[data-evidence-list]")).toBeNull();
    expect([sent(fetcher, LOG), sent(fetcher, EVIDENCE_LOG), changed.mock.calls]).toEqual([[], [], []]);
    expect(document.querySelector("[data-retrieval-form] button[type=submit]")!.getAttribute("aria-disabled")).toBeNull();
  });

  it("records the evidence opened while it is ticked, with its own options", async () => {
    const fetcher = outlineServer();
    const { changed } = await searched();
    record();
    await settle();
    option("evidence-windows", "3");
    option("evidence-origin", "extended");
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await confirm();
    await vi.waitFor(() => expect(sent(fetcher, EVIDENCE_LOG)).toEqual([{ query: "digital twin definition", citekey: OVERVIEW, log: SURVEY, windows: "3", origin: "extended", expect: "c".repeat(64) }]));
    await vi.waitFor(() => expect(document.querySelector("[data-evidence-list]")?.textContent).toContain("Logged window."));
    expect(changed).toHaveBeenCalledTimes(1);
  });

  it("shows the results of a search the log could not take, with the core's reason", async () => {
    outlineServer({ logged: { log_error: "No draft at x and no dossier for it; check the --log path.", logged: null } });
    await searched();
    record();
    submit();
    await confirm();
    await vi.waitFor(() => expect(document.querySelector('[data-retrieval] [role="alert"]')?.textContent).toBe("No draft at x and no dossier for it; check the --log path."));
    expect(hits()).toHaveLength(1);
  });

  it.each([["", 200], [" and it fails", 500]])("drops evidence that arrives after a newer search%s", async (_, status) => {
    let done: (value: unknown) => void = () => undefined;
    outlineServer({ evidence: () => new Promise((found) => (done = found)) });
    await searched();
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await settle();
    typeQuery("asset models");
    submit();
    await vi.waitFor(() => expect(document.querySelector("[data-retrieval]")!.hasAttribute("aria-busy")).toBe(false));
    await settle();
    done(await (status === 200 ? answer({ verb: "draft retrieve evidence", command: "c", version: "1", query: "x", citekey: OVERVIEW, passages: ["Late."], passage_figures: [], chars: 5, logged: null, log_error: null, notes: [] }) : answer({ detail: "late" }, status)));
    await settle();
    expect(document.querySelector("[data-evidence-list]")).toBeNull();
    expect(document.querySelector("[data-retrieval-problem]")).toBeNull();
  });

  it("opens the console for no search and no evidence", async () => {
    outlineServer();
    await searched();
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-evidence-list]")).not.toBeNull());
    record();
    submit();
    await confirm();
    await vi.waitFor(() => expect(hits()).toHaveLength(1));
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await confirm();
    await vi.waitFor(() => expect(document.querySelector("[data-evidence-list]")?.textContent).toContain("Logged window."));
    expect(useConsoleStore().entries).toHaveLength(4);
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("says what the log holds, in the core's words", async () => {
    outlineServer();
    const entry = stepsEntry();
    await split("search", 1000, "", entry);
    const told = entry.stages.find((stage) => stage.id === "evidence")!.tasks.map((task) => task.evidence);
    expect(told).toHaveLength(2);
    expect(document.querySelector("[data-retrieval-told]")!.textContent!.trim()).toBe(told[0]);
  });
});

describe("the options under More", () => {
  const names = () => [...document.querySelectorAll("[data-retrieval-options] [data-field]")].map((found) => found.getAttribute("data-field"));

  it("are closed at first, and hold the log's own only while it is ticked", async () => {
    const fetcher = outlineServer();
    await searched();
    expect(document.querySelector<HTMLDetailsElement>("[data-retrieval-options]")!.open).toBe(false);
    expect(names()).toEqual(["search-k", "search-chars", "search-unit", "search-collection", "evidence-chars", "evidence-windows"]);
    record();
    await settle();
    expect(names()).toEqual([
      "search-k", "search-chars", "search-unit", "search-collection", "search-origin", "search-section",
      "evidence-chars", "evidence-windows", "evidence-origin",
    ]);
    option("search-section", FIRST);
    record(false);
    option("search-k", "2");
    option("search-collection", "twins");
    option("search-unit", "document");
    option("evidence-chars", "80");
    await settle();
    submit();
    await vi.waitFor(() => expect(asked(fetcher, "/api/draft/retrieve/search?")).toHaveLength(2));
    expect(Object.fromEntries(new URL(asked(fetcher, "/api/draft/retrieve/search?")[1]!, "http://x").searchParams)).toEqual({ q: "digital twin definition", unit: "document", k: "2", collection: "twins" });
    await vi.waitFor(() => expect(document.querySelector("[data-retrieval-form]")!.closest("[aria-busy]")).toBeNull());
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(asked(fetcher, "/api/draft/retrieve/evidence?")[0]).toContain("chars=80"));
  });

  it("take the section's own text only for whole papers, and send none that is hidden", async () => {
    const fetcher = outlineServer();
    await searched();
    record();
    option("search-unit", "document");
    await settle();
    expect(names()).toContain("search-y_prev");
    option("search-y_prev", "My own words.");
    option("search-unit", "passage");
    await settle();
    submit();
    await confirm();
    await vi.waitFor(() => expect(sent(fetcher, LOG)).toEqual([{ query: "digital twin definition", log: SURVEY, unit: "passage", expect: "c".repeat(64) }]));
  });

  it("are named in words", async () => {
    outlineServer();
    await searched();
    record();
    option("search-unit", "document");
    await settle();
    const label = (id: string) => document.querySelector(`label[for="retrieval-${id}"]`)!.textContent;
    expect([label("search-chars"), label("evidence-chars"), label("search-y_prev")]).toEqual(["Characters in each extract", "Characters in each extract", "The section's own text"]);
    expect(document.querySelector("#retrieval-search-y_prev-help")!.textContent).toBe("What you wrote in this section. A second round searches with it added to the query.");
  });

  it("name whole papers as papers, not paragraphs", async () => {
    let rows = [{ ...HIT_ROWS[2]! }];
    outlineServer({ search: () => answer(searchAnswer("x", rows)) });
    await split("search");
    typeQuery("asset models");
    submit();
    await vi.waitFor(() => expect(document.querySelector("#retrieval-title")!.textContent).toBe("Retrieval · 1 paper"));
    expect(document.querySelector("[data-hits]")!.getAttribute("aria-label")).toBe("Papers, best first");
    rows = [];
    submit();
    await vi.waitFor(() => expect(document.querySelector("[data-retrieval]")!.textContent).toContain("No paper matches."));
  });

  it("open on a value that cannot be, and send nothing until it is put right", async () => {
    const fetcher = outlineServer();
    await searched();
    const more = () => document.querySelector<HTMLDetailsElement>("[data-retrieval-options]")!.open;
    option("search-k", "many");
    submit();
    await vi.waitFor(() => expect(document.querySelector('[data-field="search-k"] [role="alert"]')?.textContent).toBe("Number of results takes a whole number."));
    expect(more()).toBe(true);
    expect(document.querySelector("#retrieval-search-k")!.getAttribute("aria-invalid")).toBe("true");
    expect(asked(fetcher, "/api/draft/retrieve/search?")).toHaveLength(1);
    option("search-k", "");
    option("evidence-windows", "x");
    hits()[0]!.querySelector<HTMLButtonElement>("[data-evidence]")!.click();
    await vi.waitFor(() => expect(document.querySelector('[data-field="evidence-windows"] [role="alert"]')).not.toBeNull());
    expect(asked(fetcher, "/api/draft/retrieve/evidence")).toEqual([]);
  });

  it("show the server's word on one of them beside it, and any other above the results", async () => {
    let detail = "k: Input should be less than or equal to 100";
    outlineServer({ search: () => answer({ detail }, 422) });
    await split("search");
    typeQuery("asset models");
    submit();
    await vi.waitFor(() => expect(document.querySelector('[data-field="search-k"] [role="alert"]')?.textContent).toBe(detail));
    detail = "Something else.";
    submit();
    await vi.waitFor(() => expect(document.querySelector("[data-retrieval-problem]")?.textContent).toContain("Something else."));
    expect(useConsoleStore().last!.failed).toBe(true);
  });
});
