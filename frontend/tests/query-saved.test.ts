import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useAgentStore } from "@/stores/agent";

import { answer } from "./corpus-data";
import { unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { button, LIVE, OPENED, page, press, queryAt, rested, stubQueryPage, tell, words, written } from "./query-dom";
import { gone, OVERVIEW, posted, QUERY, SAVED_ID, savedQuery, savedSummary, sent, SYNC } from "./query-data";

const SAVE = "/api/draft/query/save";
const COPY = "/api/draft/query/copy";

beforeEach(stubQueryPage);
afterEach(unmountAll);

describe("Save", () => {
  it("saves every passage shown, names the file in the address, and then reads Saved", async () => {
    const { fetcher, router } = await queryAt(`/corpus/query?q=${QUERY}`);
    (page().querySelector("input[type=checkbox]") as HTMLElement).click();
    await press("Save");
    const [body] = posted(fetcher, SAVE);
    expect(body).toMatchObject({ query: QUERY, mode: "keyword", k: 10 });
    expect(Object.keys(body!).sort()).toEqual(["k", "mode", "query", "refs"]);
    expect(body!.refs).toHaveLength(3);
    expect(router.currentRoute.value.query).toEqual({ q: QUERY, saved: SAVED_ID });
    expect(button("Saved ✓").getAttribute("aria-disabled")).toBe("true");
    expect(sent(fetcher, "show")).toEqual([]);
    await press("Saved ✓");
    expect(posted(fetcher, SAVE)).toHaveLength(1);
  });

  it("shows the saved file after a reload, and saving a new search there updates the same file", async () => {
    const { fetcher } = await queryAt(OPENED);
    expect(sent(fetcher, "show")).toEqual([`/api/draft/query/show?id=${SAVED_ID}`]);
    expect(sent(fetcher, "run")).toEqual([]);
    await press("Run again", page().querySelector("[data-saved-banner]")!);
    await press("Save");
    expect(posted(fetcher, SAVE)[0]).toMatchObject({ id: SAVED_ID });
  });

  it("starts a new file for another query", async () => {
    const { fetcher, router } = await queryAt(OPENED);
    const box = page().querySelector<HTMLInputElement>("[data-query-box]")!;
    box.value = "another";
    box.dispatchEvent(new Event("input"));
    box.form!.dispatchEvent(new Event("submit", { cancelable: true }));
    await rested();
    expect(router.currentRoute.value.query).toEqual({ q: "another" });
    expect(words("[data-saved-banner]")).toEqual([]);
    await press("Save");
    expect(posted(fetcher, SAVE)[0]).not.toHaveProperty("id");
  });

  it.each([
    ["answers", () => answer(savedQuery())],
    ["fails", () => gone("It was deleted.")],
  ])("leaves the next query alone when a slow save %s", async (_how, late) => {
    let settled!: (value: unknown) => void;
    const { router, fetcher } = await queryAt(`/corpus/query?q=${QUERY}`, { save: () => new Promise((done) => (settled = done)) });
    await press("Save");
    await router.push("/corpus/query?q=other");
    await rested();
    settled(await late());
    await rested();
    expect(router.currentRoute.value.query).toEqual({ q: "other" });
    expect(words("[data-saved-banner]")).toEqual([]);
    expect(words("[data-query-notice]")).toEqual([]);
    expect(button("Save")).toBeDefined();
    await press("Summarise with agent");
    expect(posted(fetcher, "/api/agent/summary")[0]).not.toHaveProperty("saved");
  });

  it("shows a file's own summary, not one written from other passages for the same words", async () => {
    await queryAt(OPENED, { show: () => answer(savedQuery({ summary: savedSummary({ text: "The file's own." }) })) });
    await tell({ text: "From elsewhere.", given: [{ citekey: SYNC, kind: "passage", index: 11, digest: "f".repeat(64) }] });
    expect(words("[data-query-summary]")[0]).toContain("The file's own.");
    expect(button("Saved ✓")).toBeDefined();
  });

  it("sends the summary's id, never its text", async () => {
    const { fetcher } = await queryAt(`/corpus/query?q=${QUERY}`, { save: () => answer(savedQuery({ summary: savedSummary({ text: "Twins drift." }) })) });
    await tell({});
    await press("Save");
    const [body] = posted(fetcher, SAVE);
    expect(body).toMatchObject({ summary: LIVE, tab: useAgentStore().tab });
    expect(JSON.stringify(body)).not.toContain("Twins drift");
    expect(button("Saved ✓")).toBeDefined();
    expect(words("[data-query-summary]")[0]).toContain("saved with this query");
  });

  it("says the summary is saved once the server filed it, without a second save", async () => {
    const { fetcher } = await queryAt(`/corpus/query?q=${QUERY}`, { "/api/agent/summary": () => answer({ id: LIVE }, 202) });
    await press("Save");
    await press("Summarise with agent");
    expect(posted(fetcher, "/api/agent/summary")[0]).toMatchObject({ saved: SAVED_ID });
    await tell({ state: "writing", text: "", check: null });
    expect(button("Saved ✓")).toBeDefined();
    await tell({ saved: SAVED_ID });
    expect(words("[data-query-summary]")[0]).toContain("saved with this query");
    expect(posted(fetcher, SAVE)).toHaveLength(1);
    expect(button("Saved ✓")).toBeDefined();
  });

  it("offers Save again for a summary that was not filed", async () => {
    await queryAt(`/corpus/query?q=${QUERY}`);
    await press("Save");
    await tell({ saved: null });
    expect(button("Save")).toBeDefined();
    expect(words("[data-query-summary]")[0]).toContain("check it against them");
  });

  it("says why it could not save, and saves a deleted query as a new one", async () => {
    const message = `There is no saved query \`${SAVED_ID}\`: it was deleted, or never saved here.`;
    let deleted = false;
    const { fetcher, router } = await queryAt(OPENED, {
      show: () => (deleted ? gone(message) : answer(savedQuery())),
      save: (_url, body) => (body!.id ? gone(message) : answer(savedQuery({ id: "20261223-stale-twin-ffffff" }))),
    });
    await press("Run again", page().querySelector("[data-saved-banner]")!);
    deleted = true;
    await press("Save");
    expect(words("[data-query-notice]")).toEqual([`${message} Save again to keep it as a new one.`]);
    expect(router.currentRoute.value.query).toEqual({ q: QUERY });
    await press("Save");
    expect(posted(fetcher, SAVE)[1]).not.toHaveProperty("id");
    expect(router.currentRoute.value.query.saved).toBe("20261223-stale-twin-ffffff");
  });

  it("keeps the file's name when only the summary is gone", async () => {
    const message = "The webapp no longer holds that summary. Summarise again.";
    const { router } = await queryAt(OPENED, { save: () => gone(message) });
    await tell({});
    await press("Save");
    expect(words("[data-query-notice]")).toEqual([message]);
    expect(router.currentRoute.value.query.saved).toBe(SAVED_ID);
  });

  it("says beside Summarise again why it is off when no paper is left to hold that line", async () => {
    await queryAt(OPENED, { show: () => answer(savedQuery({ papers: [], summary: savedSummary() })) });
    useAgentStore().$patch({ session: null });
    await settle();
    const again = button("Summarise again");
    expect(again.disabled).toBe(true);
    const line = document.getElementById(again.getAttribute("aria-describedby")!)!;
    expect(line.closest("[data-query-summary]")).not.toBeNull();
    expect(line.textContent).toBe(again.title);
  });

  it("says the paper changed", async () => {
    const message = "The paper's text changed since it was shown; open it again.";
    await queryAt(`/corpus/query?q=${QUERY}`, { save: () => answer({ refusal: { reason: "conflict", message, exit_code: 1 } }, 409) });
    await press("Save");
    expect(words("[data-query-notice]")).toEqual([message]);
  });
});

describe("Copy", () => {
  it("copies the server's text for the ticked passages, with the summary by its id", async () => {
    const { fetcher } = await queryAt(`/corpus/query?q=${QUERY}`);
    await tell({});
    (page().querySelector(`input[aria-label="Tick passage 3, ${OVERVIEW}"]`) as HTMLElement).click();
    await press("Copy");
    const [body] = posted(fetcher, COPY);
    expect(body).toMatchObject({ query: QUERY, mode: "keyword", refs: [{ citekey: OVERVIEW }], summary: LIVE });
    expect(written).toHaveBeenCalledWith("copied text");
    expect(button("Copied ✓")).toBeDefined();
    (page().querySelector("input[type=checkbox]") as HTMLElement).click();
    await settle();
    expect(button("Copy")).toBeDefined();
  });

  it("copies a saved query from its file while nothing is ticked", async () => {
    const { fetcher } = await queryAt(OPENED);
    await press("Copy");
    expect(posted(fetcher, COPY)).toEqual([{ id: SAVED_ID }]);
    (page().querySelector("input[type=checkbox]") as HTMLElement).click();
    await settle();
    await press("Copy");
    expect(posted(fetcher, COPY)[1]).toMatchObject({ query: QUERY, refs: [{ citekey: SYNC }] });
  });

  it("leaves out a summary that is not finished", async () => {
    const { fetcher } = await queryAt(`/corpus/query?q=${QUERY}`);
    await tell({ state: "writing", text: "", check: null });
    await press("Copy");
    expect(posted(fetcher, COPY)[0]).not.toHaveProperty("summary");
  });

  it("says when the browser or the server would not", async () => {
    await queryAt(`/corpus/query?q=${QUERY}`);
    written.mockRejectedValue(new Error("denied"));
    await press("Copy");
    expect(words("[data-query-notice]")).toEqual(["The browser would not copy to the clipboard."]);
    unmountAll();
    await queryAt(`/corpus/query?q=${QUERY}`, { copy: () => answer({ refusal: { reason: "conflict", message: "Changed.", exit_code: 1 } }, 409) });
    await press("Copy");
    expect(words("[data-query-notice]")).toEqual(["Changed."]);
  });
});
