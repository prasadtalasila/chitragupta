import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { answer, collections } from "./corpus-data";
import { unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { OPENED, page, press, queryAt, rested, stubQueryPage, tell, words } from "./query-dom";
import { FILED, posted, QUERY, queryRun, SAVED_ID, savedList, savedQuery, savedRow, sent, TWINS } from "./query-data";

const AT = `/corpus/query?q=${QUERY}`;
const LEFT = "The collection “Digital Twins” is no longer in your .bib, so this query was not run again. Its saved results are unchanged.";
const NONE = { "/api/corpus/ledger": () => answer(collections([])) };

beforeEach(stubQueryPage);
afterEach(unmountAll);

function picker(): HTMLSelectElement | null {
  return page().querySelector('select[aria-label="Collection"]');
}

async function choose(slug: string): Promise<void> {
  picker()!.value = slug;
  picker()!.dispatchEvent(new Event("change"));
  await rested();
}

describe("the Query page's Collection filter", () => {
  it("lists every collection with its count, and is absent when there is none", async () => {
    await queryAt(AT, FILED);
    expect([...picker()!.options].map((option) => option.textContent!.trim())).toEqual(["All collections", "Digital Twins (3)", "Digital Twins / Operations (2)"]);
    unmountAll();
    await queryAt(AT);
    expect(picker()).toBeNull();
  });

  it.each([["", ""], ["&mode=semantic", "&semantic=true"]])("asks again at once in either mode, and All asks the whole corpus", async (mode, semantic) => {
    const { fetcher, router } = await queryAt(`${AT}${mode}`, FILED);
    await choose("twins");
    expect(sent(fetcher, "run").at(-1)).toBe(`/api/draft/query/run?q=stale+twin${semantic}&collection=twins`);
    expect(router.currentRoute.value.query.collection).toBe("twins");
    expect(words("[data-query-count]")[0]).toMatch(/^2 papers in Digital Twins · ranked by /);
    await choose("");
    expect(sent(fetcher, "run").at(-1)).toBe(`/api/draft/query/run?q=stale+twin${semantic}`);
    expect(sent(fetcher, "run")).toHaveLength(3);
  });

  it("is kept by the switch, by Enter and by the address", async () => {
    const { fetcher } = await queryAt(`${AT}&collection=twins`, FILED);
    expect(picker()!.value).toBe("twins");
    page().querySelector<HTMLButtonElement>("[role=switch]")!.click();
    await rested();
    expect(sent(fetcher, "run").at(-1)).toBe("/api/draft/query/run?q=stale+twin&semantic=true&collection=twins");
    page().querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
    await rested();
    expect(sent(fetcher, "run")).toHaveLength(3);
    expect(sent(fetcher, "run").at(-1)).toContain("collection=twins");
  });

  it("shows a collection the .bib no longer has, by its slug or its saved name", async () => {
    await queryAt(`${AT}&collection=old`, { ...NONE, run: () => answer({ refusal: { reason: "usage", message: "no collection 'old'", exit_code: 2 } }, 400) });
    expect(picker()!.selectedOptions[0]!.textContent!.trim()).toBe("old");
    expect(words("[role=alert]")).toEqual(["no collection 'old'"]);
    unmountAll();
    await queryAt(OPENED, { ...NONE, show: () => answer(savedQuery({ collection: TWINS })) });
    expect(picker()!.selectedOptions[0]!.textContent!.trim()).toBe("Digital Twins");
  });

  it("is saved, copied and summarised with the query", async () => {
    const { fetcher } = await queryAt(`${AT}&collection=twins`, { ...FILED, "/api/agent/summary": () => answer({ id: "0123456789abcdef" }, 202) });
    await press("Copy");
    await press("Summarise with agent");
    await press("Save");
    for (const path of ["/api/draft/query/copy", "/api/agent/summary", "/api/draft/query/save"]) expect(posted(fetcher, path)[0]).toMatchObject({ query: QUERY, collection: "twins" });
  });

  it("never shows a summary of the same words asked elsewhere", async () => {
    await queryAt(`${AT}&collection=twins`, FILED);
    await tell({});
    expect(words("[data-query-summary]")).toEqual([]);
    await tell({ id: "fedcba9876543210", collection: "twins" });
    expect(words("[data-query-summary]")).toHaveLength(1);
  });
});

describe("a saved query's collection", () => {
  const show = () => answer(savedQuery({ collection: TWINS }));
  const list = () => answer(savedList([savedRow(SAVED_ID, { collection: TWINS })]));

  it("is named in the list and used when it is run again", async () => {
    const { fetcher } = await queryAt("/corpus/query?tab=saved", { ...FILED, show, list });
    expect(words("[data-saved-facts]")).toEqual(["23 Dec 2026 · Keywords · Digital Twins · 2 papers, 3 passages · No summary"]);
    await press("Run again");
    expect(sent(fetcher, "run")).toEqual(["/api/draft/query/run?q=stale+twin&collection=twins"]);
    expect(words("[data-run-again]")).toHaveLength(1);
  });

  it("names the collection when the saved result was empty", async () => {
    await queryAt(OPENED, { ...FILED, show: () => answer(savedQuery({ collection: TWINS, papers: [] })) });
    expect(words("[data-query-reason]")).toEqual(["No paper in Digital Twins answers this query."]);
  });

  it("runs nothing once the collection is gone, and says so in its row", async () => {
    const { fetcher, router } = await queryAt("/corpus/query?tab=saved", { ...NONE, show, list });
    await press("Run again");
    expect(words("[data-saved-gone]")).toEqual([LEFT]);
    expect(router.currentRoute.value.query.tab).toBe("saved");
    expect(sent(fetcher, "run")).toEqual([]);
  });

  it("leaves the opened results on screen once the collection is gone", async () => {
    const { fetcher } = await queryAt(OPENED, { ...NONE, show });
    await press("Run again");
    expect(words("[data-query-notice]")).toEqual([LEFT]);
    expect(page().querySelectorAll("[data-query-paper]")).toHaveLength(2);
    expect(sent(fetcher, "run")).toEqual([]);
  });

  it("lets the server answer when the collections cannot be listed", async () => {
    const { fetcher } = await queryAt(OPENED, { "/api/corpus/ledger": () => Promise.reject(new TypeError("network")), show });
    await press("Run again");
    expect(sent(fetcher, "run")).toHaveLength(1);
  });

  it("runs nothing when another query was asked while the collections were listed", async () => {
    let listed!: (value: unknown) => void;
    let asked = 0;
    const ledger = () => ((asked += 1) === 1 ? answer(collections()) : new Promise((done) => (listed = done)));
    const { fetcher, router } = await queryAt(OPENED, { "/api/corpus/ledger": ledger, show, run: () => answer(queryRun({ query: "other" })) });
    await press("Run again");
    await router.push("/corpus/query?q=other");
    await rested();
    listed(await answer(collections()));
    await settle();
    expect(sent(fetcher, "run")).toEqual(["/api/draft/query/run?q=other"]);
  });
});
