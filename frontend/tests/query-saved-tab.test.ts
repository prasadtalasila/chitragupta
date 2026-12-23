import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DELAY } from "@/search/schedule";

import { answer } from "./corpus-data";
import { unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { button, OPENED, page, press, queryAt, rested, stubQueryPage, words } from "./query-dom";
import { FACTORY, gone, PAPERS, posted, QUERY, queryRun, SAVED_ID, savedList, savedQuery, savedRow, savedSummary, sent, WINDOWED } from "./query-data";

const SAVE = "/api/draft/query/save";

beforeEach(stubQueryPage);
afterEach(unmountAll);

describe("a saved query opened", () => {
  it("shows its results, marked words and summary under the day it was saved", async () => {
    await queryAt(OPENED, { show: () => answer(savedQuery({ summary: savedSummary() })) });
    expect(words("[data-saved-banner] p")).toEqual(["Saved 23 Dec 2026."]);
    expect(words("[data-query-paper] h3")).toEqual(["State Synchronisation", "Definitions"]);
    expect(page().querySelectorAll("mark").length).toBeGreaterThan(0);
    expect(words("[data-query-summary]")[0]).toContain("Written by the agent on 23 Dec 2026 · saved with this query");
    expect(button("Saved ✓")).toBeDefined();
    await press("Hide");
    expect(words("[data-query-summary]")).toEqual([]);
  });

  it("says the corpus changed, and that an empty result was empty", async () => {
    await queryAt(OPENED, { show: () => answer(savedQuery({ changed: true, papers: [] })) });
    expect(words("[data-saved-banner] p")).toEqual(["Saved 23 Dec 2026. The corpus has changed since, so the results and summary may be out of date."]);
    expect(words("[data-query-reason]")).toEqual(["The corpus returned nothing for this query."]);
  });

  it("opens by its name alone, filling the box and the mode", async () => {
    await queryAt(`/corpus/query?saved=${SAVED_ID}`, { show: () => answer(savedQuery({ mode: "semantic", terms: [] })) });
    expect(page().querySelector<HTMLInputElement>("[data-query-box]")!.value).toBe(QUERY);
    expect(page().querySelector("[role=switch]")!.getAttribute("aria-checked")).toBe("true");
  });

  it("says when it is gone", async () => {
    await queryAt(OPENED, { show: () => gone("There is no saved query.") });
    expect(words("[role=alert]")).toEqual(["There is no saved query."]);
  });

  it("runs again, lists what is new and gone, and writes nothing", async () => {
    const { fetcher } = await queryAt(OPENED, { run: () => answer(queryRun({ papers: [PAPERS[0]!, WINDOWED] })) });
    await press("Run again", page().querySelector("[data-saved-banner]")!);
    expect(sent(fetcher, "run")).toHaveLength(1);
    expect(words("[data-run-again] p")).toEqual(["Searched again now. The saved copy of 23 Dec 2026 changes only when you save.", `New: ${FACTORY}`, "Gone: Definitions"]);
    expect(posted(fetcher, SAVE)).toEqual([]);
    expect(button("Save")).toBeDefined();
  });

  it("says when running again finds the same papers, and on Enter too", async () => {
    await queryAt(OPENED);
    page().querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
    await rested();
    expect(words("[data-run-again] p").at(-1)).toBe("The same papers as before.");
  });
});

describe("the Saved tab", () => {
  const rows = [savedRow("20261223-a-000001", { query: "stale state", summary: true }), savedRow("20261209-b-000002", { query: "old model", mode: "semantic", saved_at: "2026-12-09T10:00:00+01:00", papers: 1, passages: 1, changed: true })];

  it("is reached from the page's heading, and New keeps the query", async () => {
    const { router } = await queryAt(`/corpus/query?q=${QUERY}`);
    const tabs = () => [...document.querySelectorAll<HTMLAnchorElement>("[data-query-tabs] a")];
    expect(tabs().map((tab) => [tab.textContent?.trim(), tab.getAttribute("aria-current")])).toEqual([["New", "page"], ["Saved", null]]);
    tabs()[1]!.click();
    await rested();
    expect(router.currentRoute.value.query).toEqual({ q: QUERY, tab: "saved" });
    expect(page().querySelector("[data-query-box]")).toBeNull();
    tabs()[0]!.click();
    await rested();
    expect(router.currentRoute.value.query).toEqual({ q: QUERY });
  });

  it("lists each query with its day, mode, counts, summary and whether the corpus changed", async () => {
    await queryAt("/corpus/query?tab=saved", { list: () => answer(savedList(rows)) });
    expect(words("[data-saved-row] h3")).toEqual(["stale state", "old model"]);
    expect(words("[data-saved-facts]")).toEqual(["23 Dec 2026 · Keywords · 2 papers, 3 passages · Summary", "9 Dec 2026 · Semantic · 1 paper, 1 passage · No summary"]);
    expect(words("[data-saved-changed]")).toEqual(["Corpus changed since"]);
  });

  it("opens a row, and runs one again", async () => {
    const { router, fetcher } = await queryAt("/corpus/query?tab=saved");
    await press("Open");
    expect(router.currentRoute.value.query).toEqual({ saved: SAVED_ID, q: QUERY });
    expect(sent(fetcher, "run")).toEqual([]);
    await router.push("/corpus/query?tab=saved");
    await rested();
    await press("Run again");
    expect(router.currentRoute.value.query.saved).toBe(SAVED_ID);
    expect(sent(fetcher, "run")).toHaveLength(1);
    expect(words("[data-run-again]")).toHaveLength(1);
  });

  it("deletes one only after asking", async () => {
    let left = rows;
    const { fetcher } = await queryAt("/corpus/query?tab=saved", { list: () => answer(savedList(left)), delete: () => answer({ verb: "draft query delete", command: "x", version: "1", notes: [], id: rows[0]!.id }) });
    await press("Delete");
    const dialog = document.querySelector('[role="dialog"]')!;
    expect(dialog.textContent).toContain("Delete this saved query?");
    expect(dialog.textContent).toContain("stale state");
    await press("Cancel", dialog);
    expect(posted(fetcher, "/api/draft/query/delete")).toEqual([]);
    await press("Delete");
    left = rows.slice(1);
    await press("Delete", document.querySelector('[role="dialog"]')!);
    expect(posted(fetcher, "/api/draft/query/delete")).toEqual([{ id: rows[0]!.id }]);
    expect(words("[data-saved-row] h3")).toEqual(["old model"]);
  });

  it("offers only Delete for a damaged file, and says when a delete was refused", async () => {
    await queryAt("/corpus/query?tab=saved", { list: () => answer(savedList([], ["20261223-broken-0a1b2c"])), delete: () => gone("It was deleted.") });
    expect(words("[data-saved-row]")[0]).toContain("20261223-broken-0a1b2c");
    expect(words("[data-saved-row]")[0]).toContain("This file is damaged and can only be deleted.");
    expect(words("[data-saved-row] button")).toEqual(["Delete"]);
    await press("Delete");
    await press("Delete", document.querySelector('[role="dialog"]')!);
    expect(words("[data-saved-problem]")).toEqual(["It was deleted."]);
  });

  it("tells a file from a later version apart from a damaged one, and offers nothing for it", async () => {
    await queryAt("/corpus/query?tab=saved", { list: () => answer(savedList([], [], ["20271223-later-0a1b2c"])) });
    expect(words("[data-saved-row]")).toEqual(["20271223-later-0a1b2c A later version of chitragupta saved this. Update chitragupta to read it."]);
    expect(words("[data-saved-row] button")).toEqual([]);
    expect(words("[data-saved-none]")).toEqual([]);
  });

  it("filters over the query's text, on the server", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const { fetcher } = await queryAt("/corpus/query?tab=saved", { list: (url) => answer(savedList(url.searchParams.get("find") ? [] : rows)) });
    const box = page().querySelector<HTMLInputElement>('input[aria-label="Filter saved queries"]')!;
    box.value = "zebra";
    box.dispatchEvent(new Event("input"));
    await vi.advanceTimersByTimeAsync(DELAY);
    await settle();
    vi.useRealTimers();
    expect(sent(fetcher, "list")).toEqual(["/api/draft/query/list", "/api/draft/query/list?find=zebra"]);
    expect(words("[data-saved-none]")).toEqual(["No saved query holds that text."]);
  });

  it("says there is none yet, or that the list could not load", async () => {
    await queryAt("/corpus/query?tab=saved", { list: () => answer(savedList([])) });
    expect(words("[data-saved-none]")).toEqual(["No saved queries yet. Run one in New, then save it."]);
    unmountAll();
    await queryAt("/corpus/query?tab=saved", { list: () => Promise.reject(new TypeError("network")) });
    expect(words("[data-saved-problem]")).toEqual(["The server is not answering."]);
  });
});
