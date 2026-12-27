import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import * as client from "@/api/client";
import { findRows } from "@/api/explorer";
import { parseQuery } from "@/explorer/query";
import { SEARCH_BOX } from "@/search/focus";
import { DELAY } from "@/search/schedule";
import { useConsoleStore } from "@/stores/console";
import { useDetailStore } from "@/stores/detail";
import { KEPT, useExplorerStore } from "@/stores/explorer";
import { useLayoutStore } from "@/stores/layout";
import { usePaperStore } from "@/stores/paper";
import { useQuickStore } from "@/stores/quick";

import { answer, ROWS, summary } from "./corpus-data";
import { asked, explorerServer } from "./explorer-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./paper-dom";

const OVERVIEW = "sample_dt_overview_2024";

beforeEach(async () => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  await mountWithApp({ render: () => h("p") });
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

async function rested() {
  await vi.advanceTimersByTimeAsync(DELAY);
  await settle();
}

describe("the explorer store", () => {
  it("asks once per change of the rows' key, and never for a new selection", async () => {
    const fetcher = explorerServer();
    const explorer = useExplorerStore();
    explorer.show(parseQuery({ q: "t" }));
    explorer.show(parseQuery({ q: "twin" }));
    await rested();
    expect(asked(fetcher, "/api/corpus/ledger")).toEqual(["/api/corpus/ledger?list=true&find=twin&sort=match"]);
    explorer.show(parseQuery({ q: "twin", sel: OVERVIEW }));
    await rested();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(explorer.selected?.citekey).toBe(OVERVIEW);
  });

  it("reads its lists again once a job may have changed them, keeping the rows on screen until then", async () => {
    const plan = { rows: [...ROWS] };
    const fetcher = explorerServer(plan);
    const explorer = useExplorerStore();
    explorer.forget();
    await rested();
    expect(fetcher).not.toHaveBeenCalled();
    explorer.show(parseQuery({ sort: "year" }));
    await rested();
    explorer.show(parseQuery({}));
    await rested();
    plan.rows = ROWS.slice(1);
    explorer.forget();
    expect(explorer.rows).toHaveLength(ROWS.length);
    await rested();
    expect(explorer.rows).toHaveLength(ROWS.length - 1);
    expect(fetcher).toHaveBeenCalledTimes(3);
    explorer.show(parseQuery({ sort: "year" }));
    await rested();
    expect(fetcher).toHaveBeenCalledTimes(4);
    explorer.show(parseQuery({}));
    await rested();
    expect(fetcher).toHaveBeenCalledTimes(4);
  });

  it("logs a search the person typed, or its refusal, and never the table's own listing", async () => {
    explorerServer();
    const explorer = useExplorerStore();
    explorer.show(parseQuery({}));
    await rested();
    expect(useConsoleStore().entries).toEqual([]);
    explorer.show(parseQuery({ q: "twin" }));
    await rested();
    expect(useConsoleStore().last).toMatchObject({ command: "corpus ledger", failed: false });
    expect(useConsoleStore().last!.text).toBe("Find: twin\nPapers: 5");
    explorerServer({ absent: true });
    explorer.show(parseQuery({ q: "none" }));
    await rested();
    expect(useConsoleStore().last!.text).toContain("View: no_ledger");
    explorerServer({ fail: 500 });
    explorer.show(parseQuery({ q: "sync" }));
    await rested();
    expect(useConsoleStore().last).toMatchObject({ command: null, title: "corpus ledger", text: "The list could not load (500: boom).", failed: true });
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("runs a key again when its timer fires after its answer came", async () => {
    const served = explorerServer();
    let release: () => void = () => undefined;
    const held = new Promise<void>((done) => (release = done));
    const fetcher = vi.fn(async (path: string) => {
      if (path.includes("find=a&")) await held;
      return served(path);
    });
    vi.stubGlobal("fetch", fetcher);
    const explorer = useExplorerStore();
    explorer.show(parseQuery({ q: "a" }));
    await rested();
    explorer.show(parseQuery({ q: "b" }));
    await rested();
    explorer.show(parseQuery({ q: "b" }));
    release();
    await settle();
    await rested();
    expect(asked(fetcher, "/api/corpus/ledger?list=true&find=b")).toHaveLength(2);
    expect(explorer.state).toBe("ready");
  });

  it("keeps the last five lists, and shows a kept one with no request", async () => {
    const fetcher = explorerServer();
    const explorer = useExplorerStore();
    for (const status of ["parsed", "no_pdf", "discovered", "parse_failed", "a", "b"]) {
      explorer.show(parseQuery({ status }));
      await rested();
    }
    expect(explorer.order).toHaveLength(KEPT);
    explorer.show(parseQuery({ status: "b" }));
    expect(explorer.state).toBe("ready");
    explorer.remember(120);
    expect(explorer.scrollTop[explorer.key]).toBe(120);
    explorer.show(parseQuery({ status: "parsed" }));
    await rested();
    expect(fetcher).toHaveBeenCalledTimes(7);
  });

  it("holds the core's words for no ledger, and refuses a view it did not ask for", async () => {
    explorerServer({ absent: true });
    const explorer = useExplorerStore();
    explorer.show(parseQuery({}));
    await rested();
    expect(explorer.listing?.absent).toContain("corpus sync");
    vi.stubGlobal("fetch", vi.fn(() => answer(summary())));
    explorer.show(parseQuery({ q: "twin" }));
    await rested();
    expect([explorer.state, explorer.problem]).toEqual(["error", "The server sent a list this page cannot read."]);
  });

  it.each([
    [500, "error", "The list could not load (500: boom)."],
    ["offline", "offline", null],
  ] as const)("keeps a %s answer, and Try again asks afresh", async (fail, state, problem) => {
    const fetcher = explorerServer({ fail });
    const explorer = useExplorerStore();
    explorer.show(parseQuery({}));
    await rested();
    expect([explorer.state, explorer.problem]).toEqual([state, problem]);
    explorer.retry();
    await rested();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("sends the CLI's options, a field only with text to find", async () => {
    const fetcher = explorerServer();
    await findRows(parseQuery({ q: "  ", in: "title", author: "C. Chen", collection: "twins", sort: "year", desc: "1" }));
    await findRows(parseQuery({ q: "twin", in: "title" }));
    expect(asked(fetcher, "/api")).toEqual([
      "/api/corpus/ledger?list=true&author=C.+Chen&collection=twins&sort=year&desc=true",
      "/api/corpus/ledger?list=true&find=twin&in=title&sort=match",
    ]);
  });
});

describe("the detail store", () => {
  it("reads each line once per paper, and keeps a failure to ask again", async () => {
    const fetcher = explorerServer();
    const detail = useDetailStore();
    await Promise.all([detail.read("figures", OVERVIEW), detail.read("figures", OVERVIEW)]);
    await detail.read("figures", OVERVIEW);
    expect(asked(fetcher, "/api/draft/figures")).toHaveLength(1);
    explorerServer({ fail: 500 });
    await detail.read("tldr", OVERVIEW);
    expect(detail.tldr[OVERVIEW]?.state).toBe("error");
    explorerServer({ fail: "offline" });
    await detail.read("tldr", OVERVIEW);
    expect(detail.tldr[OVERVIEW]?.state).toBe("offline");
  });

  it("loads a paper without showing it, and only once", async () => {
    const fetcher = explorerServer();
    const paper = usePaperStore();
    await paper.prefetch(OVERVIEW);
    await paper.prefetch(OVERVIEW);
    expect(asked(fetcher, "/api/paper")).toHaveLength(1);
    expect(paper.shown).toBeNull();
  });
});

describe("the quick-find store", () => {
  it("asks for the groups on its own lane, and lists every choice in one order", async () => {
    const fetcher = explorerServer();
    const box = document.body.appendChild(document.createElement("input"));
    box.setAttribute(SEARCH_BOX, "");
    box.focus();
    const quick = useQuickStore();
    quick.type("fac");
    quick.type("factory");
    await rested();
    expect(asked(fetcher, "/api")).toEqual(["/api/corpus/ledger?find=factory&grouped=true&limit=5"]);
    expect(quick.open).toBe(true);
    expect(quick.choices.map((choice) => choice.kind)).toEqual(["citekey", "author", "title", "all"]);
    expect(quick.choices[1]!.label).toBe("C. Chen (1)");
    expect(quick.choices[2]!.label).toBe(ROWS[1]!.title);
    box.remove();
  });

  it("names a title-less row by its citekey", async () => {
    explorerServer();
    const quick = useQuickStore();
    quick.type("x");
    await rested();
    quick.found!.titles = [ROWS[2]!];
    expect(quick.choices[2]!.label).toBe(ROWS[2]!.citekey);
  });

  it("moves across every group, stopping at each end, and opens on a move", async () => {
    explorerServer();
    const quick = useQuickStore();
    quick.move(1);
    expect(quick.active).toBeNull();
    quick.type("factory");
    await rested();
    quick.close();
    quick.move(-1);
    expect([quick.open, quick.active]).toEqual([true, 3]);
    quick.move(1);
    expect(quick.active).toBe(3);
    quick.close();
    quick.move(1);
    quick.move(-1);
    expect(quick.active).toBe(0);
  });

  it("closes on an empty box or a failure, and clears", async () => {
    explorerServer({ fail: 500 });
    const quick = useQuickStore();
    quick.type("factory");
    await rested();
    expect([quick.open, quick.found]).toEqual([false, null]);
    quick.type("  ");
    expect(quick.open).toBe(false);
    quick.clear();
    expect(quick.text).toBe("");
  });
});
