import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import GenreCards from "@/landing/GenreCards.vue";
import { driftedLine, findingsLine } from "@/landing/findings";
import { GENRES } from "@/landing/genres";
import { draftOf } from "@/lib/draftUrls";
import { useLandingStore } from "@/stores/landing";
import { useStatusStore } from "@/stores/status";

import { items } from "./corpus-data";
import { FAILING } from "./draft-dom";
import { mountWithApp, unmountAll } from "./helpers";
import { DRIFT, drift, landingServer } from "./landing-data";
import { stubLanding } from "./landing-dom";

beforeEach(() => {
  stubLanding();
});

afterEach(unmountAll);

describe("the findings", () => {
  it("counts each list, says when there is none, and when the corpus could not be read", () => {
    expect(DRIFT.map(findingsLine)).toEqual([
      "No drift",
      "1 missing citekey, 1 renamed citekey, 1 unresolved collection, 2 candidates",
      "1 missing citekey",
      "Drift unavailable",
    ]);
    const many = drift("x", { clean: false, missing: { a: [], b: [] }, renamed: { a: { new: "b", same_pdf: false, sections: [] }, c: { new: "d", same_pdf: false, sections: [] } }, unresolved_collections: ["a", "b"], candidates: [] });
    expect(findingsLine(many)).toBe("2 missing citekeys, 2 renamed citekeys, 2 unresolved collections");
    expect([driftedLine(1), driftedLine(3)]).toEqual(["1 dossier drifted", "3 dossiers drifted"]);
  });
});

describe("the status store", () => {
  it("loads once per page load and again when asked, the drift last", async () => {
    const fetcher = landingServer();
    await mountWithApp({ render: () => h("p") });
    const status = useStatusStore();
    await status.load();
    await status.load();
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/corpus/ledger", "/api/draft/dossier/status?all=true"]);
    await status.refresh();
    expect(fetcher).toHaveBeenCalledTimes(4);
  });

  it("counts only a readable corpus's unclean dossiers as drifted", async () => {
    landingServer();
    await mountWithApp({ render: () => h("p") });
    const status = useStatusStore();
    expect(status.drifted).toBe(0);
    await status.refresh();
    expect(status.drifted).toBe(2);
  });

  it.each([
    [500, "error", "The list could not load (500: boom)."],
    ["offline", "offline", null],
  ] as const)("keeps a %s answer in each read's own state", async (answered, state, problem) => {
    landingServer({ ledger: answered, drift: answered });
    await mountWithApp({ render: () => h("p") });
    const status = useStatusStore();
    await status.refresh();
    expect([status.summaryState, status.summaryProblem, status.driftState, status.driftProblem]).toEqual([state, problem, state, problem]);
  });

  it("asks again on each visit after the first, unless a read is under way", async () => {
    const fetcher = landingServer();
    await mountWithApp({ render: () => h("p") });
    const status = useStatusStore();
    await status.revisit();
    expect(fetcher).not.toHaveBeenCalled();
    await status.refresh();
    status.driftState = "loading";
    await status.revisit();
    status.$patch({ driftState: "ready", summaryState: "loading" });
    await status.revisit();
    expect(fetcher).toHaveBeenCalledTimes(2);
    status.summaryState = "ready";
    status.driftState = "ready";
    await status.revisit();
    expect(fetcher).toHaveBeenCalledTimes(4);
  });

  it("refuses a ledger view the request cannot have produced", async () => {
    landingServer({ ledger: items(null, null) });
    await mountWithApp({ render: () => h("p") });
    const status = useStatusStore();
    await status.loadSummary();
    expect(status.summaryProblem).toBe("The server sent a list this page cannot read.");
  });
});

describe("the genre cards", () => {
  it("emits the card chosen, and Book never", async () => {
    const chosen = vi.fn();
    await mountWithApp({ render: () => h(GenreCards, { onChoose: chosen }) });
    (document.querySelector('[data-genre="thesis-chapter"]') as HTMLButtonElement).click();
    (document.querySelector('[data-genre="book"]') as HTMLButtonElement).click();
    expect(chosen.mock.calls).toEqual([[GENRES[1]]]);
  });
});


describe("the landing store's dossier list", () => {
  function listCalls(fetcher: ReturnType<typeof landingServer>): number {
    return fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/list")).length;
  }

  it("lists once for callers arriving together, each waiting for the same answer", async () => {
    const fetcher = landingServer();
    await mountWithApp({ render: () => h("p") }, {}, "/");
    const landing = useLandingStore();
    const first = landing.ensure();
    const second = landing.ensure();
    landing.problem = "unrelated";
    await Promise.all([first, second]);
    expect(landing.listed).toBe("ready");
    expect(listCalls(fetcher)).toBe(1);
    await landing.ensure();
    expect(listCalls(fetcher)).toBe(1);
  });

  it("reads the list again once for a name it does not hold, but not on its first read", async () => {
    const fetcher = landingServer();
    await mountWithApp({ render: () => h("p") }, {}, "/");
    const landing = useLandingStore();
    expect(await landing.lookup((entries) => draftOf("nope", entries))).toBeNull();
    expect(listCalls(fetcher)).toBe(1);
    expect(await landing.lookup((entries) => draftOf("dt-overview/survey", entries))).toBe(FAILING);
    expect(listCalls(fetcher)).toBe(1);
    expect(await landing.lookup((entries) => draftOf("nope", entries))).toBeNull();
    expect(listCalls(fetcher)).toBe(2);
  });

  it("does not read a failed list again, and says it failed", async () => {
    const fetcher = landingServer({ list: 500 });
    await mountWithApp({ render: () => h("p") }, {}, "/");
    const landing = useLandingStore();
    await landing.list();
    expect(landing.listed).toBe("failed");
    expect(await landing.lookup((entries) => draftOf("nope", entries))).toBeNull();
    expect(listCalls(fetcher)).toBe(1);
  });
});
