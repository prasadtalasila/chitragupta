import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { REST } from "@/explorer/lines";
import { useAgentStore } from "@/stores/agent";
import { useDetailStore } from "@/stores/detail";
import { useShellStore } from "@/stores/shell";

import { ROWS } from "./corpus-data";
import { asked, explorerServer } from "./explorer-data";
import { button, explorerAt, grid, popup, prepare, rested, row, title } from "./explorer-dom";
import { unmountAll } from "./helpers";
import { key, settle } from "./paper-dom";

const OVERVIEW = "sample_dt_overview_2024";
const SYNC = "sample_dt_sync_2023";
const INTEROP = "sample_std_interop_2021";

beforeEach(prepare);

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

function keys(): string[] {
  return [...document.querySelectorAll("[data-results-grid] [role='row'][data-citekey]")].map((row) => row.getAttribute("data-citekey") as string);
}

function header(name: string): HTMLElement {
  return [...document.querySelectorAll<HTMLElement>("[role='columnheader']")].find((head) => head.textContent?.trim() === name) as HTMLElement;
}

function type(selector: string, text: string): void {
  const box = document.querySelector(selector) as HTMLInputElement;
  box.value = text;
  box.dispatchEvent(new Event("input", { bubbles: true }));
}

describe("the explorer at 1440px", () => {
  it("lists every row with a count, and asks once per change of text, field, filter or sort, by replace", async () => {
    const { fetcher, router } = await explorerAt();
    expect(keys()).toEqual(ROWS.map((row) => row.citekey));
    expect(document.querySelector("[data-count]")?.textContent).toBe("5 · sorted by citekey");
    const replace = vi.spyOn(router, "replace");
    const push = vi.spyOn(router, "push");
    type('input[aria-label="Find papers"]', "tw");
    type('input[aria-label="Find papers"]', "twin");
    await rested();
    (document.querySelector('[aria-label="Search in"] [value="title"]') as HTMLButtonElement).click();
    await rested();
    const status = document.querySelector("select") as HTMLSelectElement;
    status.value = "parsed";
    status.dispatchEvent(new Event("change"));
    await rested();
    (document.querySelector("[data-results-scroller]") as HTMLElement).dispatchEvent(new Event("scroll"));
    header("Year").querySelector("button")!.click();
    await rested();
    expect(asked(fetcher, "/api/corpus/ledger?list")).toEqual([
      "/api/corpus/ledger?list=true&sort=citekey",
      "/api/corpus/ledger?list=true&find=twin&sort=match",
      "/api/corpus/ledger?list=true&find=twin&in=title&sort=match",
      "/api/corpus/ledger?list=true&find=twin&in=title&status=parsed&sort=match",
      "/api/corpus/ledger?list=true&find=twin&in=title&status=parsed&sort=year",
    ]);
    expect(push).not.toHaveBeenCalled();
    expect(replace).toHaveBeenCalled();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/search?q=twin&in=title&status=parsed&sort=year");
  });

  it("sorts by a header, reverses on a second click, and dims the rows while the next ones load", async () => {
    await explorerAt();
    header("Year").querySelector("button")!.click();
    await settle();
    expect(grid().classList.contains("opacity-60")).toBe(true);
    await rested();
    expect(header("Year").getAttribute("aria-sort")).toBe("ascending");
    header("Year").querySelector("button")!.click();
    await rested();
    expect(header("Year").getAttribute("aria-sort")).toBe("descending");
    expect(header("Title").getAttribute("aria-sort")).toBe("none");
  });

  it("chooses a collection, and an empty box lists every paper by citekey", async () => {
    const { router } = await explorerAt(1440, "/corpus?q=twin");
    const [, collection] = [...document.querySelectorAll("select")] as HTMLSelectElement[];
    expect(collection!.title).toBe("All");
    collection!.value = "twins";
    collection!.dispatchEvent(new Event("change"));
    await rested();
    expect(router.currentRoute.value.query.collection).toBe("twins");
    expect(collection!.title).toBe("Digital Twins (3)");
    type('input[aria-label="Find papers"]', "");
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/search?collection=twins");
    collection!.value = "";
    collection!.dispatchEvent(new Event("change"));
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/search");
  });

  it("moves the selection at both ends with the arrows, Home and End, by replace", async () => {
    const { router } = await explorerAt();
    grid().focus();
    for (const [pressed, want] of [["ArrowDown", OVERVIEW], ["ArrowUp", OVERVIEW], ["End", INTEROP], ["ArrowDown", INTEROP], ["Home", OVERVIEW]] as const) {
      expect(key(grid(), { key: pressed }).defaultPrevented).toBe(true);
      await settle();
      expect(router.currentRoute.value.query.sel).toBe(want);
    }
    expect(grid().getAttribute("aria-activedescendant")).toBe("result-row-0");
    expect(document.getElementById("result-row-0")?.getAttribute("aria-selected")).toBe("true");
    expect(key(grid(), { key: "j" }).defaultPrevented).toBe(false);
    expect(key(grid(), { key: "ArrowDown", shiftKey: true }).defaultPrevented).toBe(false);
    expect(key(grid().querySelector("button") as HTMLElement, { key: "ArrowDown" }).defaultPrevented).toBe(false);
  });

  it("asks for the selected paper's figures again after an enrich, and for none with no paper selected", async () => {
    const { fetcher } = await explorerAt();
    const asks = () => asked(fetcher, "/api/draft/figures").length;
    useDetailStore().forgetFigures();
    await rested(REST);
    expect(asks()).toBe(0);
    row(SYNC).click();
    await rested(REST);
    expect(asks()).toBe(1);
    useDetailStore().forgetFigures();
    await rested(REST);
    expect(asks()).toBe(2);
    expect(document.querySelector("[data-detail-figures]")?.textContent).toBe(`no figure index for ${SYNC}`);
  });

  it("loads nothing while the arrows move, and each line of the details once when they open", async () => {
    const { fetcher } = await explorerAt();
    grid().focus();
    for (const pressed of ["ArrowDown", "ArrowDown", "ArrowDown", "ArrowUp"]) {
      key(grid(), { key: pressed });
      await settle();
    }
    await rested(REST);
    expect(asked(fetcher, "/api/draft")).toEqual(asked(fetcher, "/api/draft/").filter((path) => !/figures|tldr|discover/.test(path)));
    key(grid(), { key: "Enter" });
    await rested(REST);
    await rested(REST);
    expect(popup()!.getAttribute("aria-label")).toBe("State Synchronisation Strategies for Operational Digital Twins");
    expect(document.querySelector("[data-detail-parse]")?.textContent).toMatch(/^parsed · /);
    expect(document.querySelector("[data-detail-figures]")?.textContent).toBe(`no figure index for ${SYNC}`);
    expect(document.querySelector("[data-detail-summary]")?.textContent).toBe("AbstractAn abstract.");
    expect(asked(fetcher, "/api/draft/figures")).toEqual([`/api/draft/figures?citekey=${SYNC}`]);
    expect(asked(fetcher, "/api/draft/tldr")).toHaveLength(1);
    const cited = document.querySelector("[data-detail-cited]")!;
    expect([...cited.querySelectorAll("a")].map((link) => link.getAttribute("href"))).toContain("#/drafts/dt-overview/survey");
    expect(asked(fetcher, "/api/draft/dossier/discover")).toHaveLength(1);
  });

  it("asks nothing for an unparsed paper's text, and says its status", async () => {
    const { fetcher } = await explorerAt(1440, `/corpus?sel=${INTEROP}&view=detail`);
    await rested(REST);
    expect(document.querySelector("[data-detail-parse]")?.textContent).toBe("Parse failed");
    expect(asked(fetcher, "/api/paper")).toEqual([]);
  });

  it("copies the citekey and says so, and asks the agent", async () => {
    const write = vi.fn(async () => undefined);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: write } });
    await explorerAt(1440, `/corpus?sel=${OVERVIEW}&view=detail`);
    button("Copy citekey").click();
    await settle();
    expect(write).toHaveBeenCalledWith(OVERVIEW);
    expect(useShellStore().said).toBe(`Copied ${OVERVIEW}`);
    button("Ask agent").click();
    await rested();
    expect(useAgentStore().draftText).toBe(`About ${OVERVIEW} (Digital Twins: Definitions, Distinctions, and a Short Taxonomy):\n\n`);
  });

  it("asks about a title-less paper by its citekey alone", async () => {
    await explorerAt(1440, `/corpus?sel=sample_dt_factory_2022&view=detail`);
    button("Ask agent").click();
    await rested();
    expect(useAgentStore().draftText).toBe("About sample_dt_factory_2022 (no title):\n\n");
    expect([popup()!.getAttribute("aria-label"), title("sample_dt_factory_2022").textContent]).toEqual(["sample_dt_factory_2022", "sample_dt_factory_2022"]);
  });

  it("lists an author's papers and asks the agent about them", async () => {
    await explorerAt(1440, "/corpus?author=C.+Chen");
    expect(document.querySelector("[data-author-heading]")?.textContent).toBe("C. Chen · Author · 5 papers in the corpus");
    button("Ask agent about this author").click();
    await rested();
    expect(useAgentStore().draftText).toBe(`Papers by C. Chen in the corpus:\n\n${ROWS.map((row) => `- ${row.citekey}`).join("\n")}\n\n`);
  });

  it.each([
    [{ fail: "never" }, "Finding papers…"],
    [{ fail: 500 }, "The list could not load (500: boom)."],
    [{ fail: "offline" }, "The corpus cannot load while the server is not answering."],
    [{ absent: true }, "No ledger at content/ledger.sqlite yet."],
    [{ rows: [] }, "No paper matches."],
  ] as const)("says %j as %s", async (plan, said) => {
    await explorerAt(1440, "/corpus", plan as never);
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain(said);
  });

  it("asks again from Try again", async () => {
    const { fetcher } = await explorerAt(1440, "/corpus", { fail: 500 });
    explorerServer();
    button("Try again").click();
    await rested();
    expect(keys()).toHaveLength(5);
    expect(fetcher).toHaveBeenCalled();
  });

  it("says one paper for an author with one", async () => {
    await explorerAt(1440, "/corpus?author=E.+Eriksen", { rows: [ROWS[2]!] });
    expect(document.querySelector("[data-author-heading]")?.textContent).toBe("E. Eriksen · Author · 1 paper in the corpus");
  });
});
