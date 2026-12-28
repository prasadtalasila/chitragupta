import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { ANOMALY, answer, collections, FACTORY, INTEROP, items, OVERVIEW, ROWS, SYNC } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { ABSENT, learnt } from "./learnt-style-data";
import { reasonOf } from "./reasons-dom";
import { all, button, chips, find, press, shown, styleAt, type, words } from "./style-page-dom";

const SEARCH = '[aria-label="Find a collection or a paper"]';
const MEASURE = "[data-measure]";
const TWINS = '[data-pick="collection:twins"]';
const paper = (key: string) => `[data-pick="paper:${key}"]`;
const LEDGER = "/api/corpus/ledger";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const offered = () => all("[data-pick]").map((each) => each.dataset.pick);
const count = () => words(find("[data-count]"));

type Served = Awaited<ReturnType<typeof styleAt>>["fetcher"];
function serve(fetcher: Served, route: (path: string) => unknown): void {
  const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => unknown;
  fetcher.mockImplementation(((path: string, init?: RequestInit) => route(path) ?? answered(path, init)) as never);
}

async function picker(given: Parameters<typeof styleAt>[1] = { learnt: ABSENT }, route?: (path: string) => unknown) {
  const mounted = await styleAt(observer, given, "&tab=papers");
  if (route) serve(mounted.fetcher, route);
  await press("[data-choose-papers]");
  return mounted;
}

const reads = (asked: (part: string) => string[], slug: string) => asked(LEDGER).filter((path) => path.includes(`collection=${slug}`));

describe("the paper picker", () => {
  it("lists the collections with their papers, then the papers with their citekeys", async () => {
    await picker();
    expect(offered()).toEqual(["collection:twins", "collection:twins.operations", ...ROWS.map((row) => `paper:${row.citekey}`)]);
    expect(words(find(TWINS))).toBe("Digital Twins 3 papers");
    expect(words(find(paper(SYNC)))).toBe(`State Synchronisation Strategies for Operational Digital Twins ${SYNC}`);
    expect(words(find(paper(FACTORY)))).toBe(`No title ${FACTORY}`);
    expect(document.activeElement).toBe(find(SEARCH));
  });

  it("has no tick boxes", async () => {
    await picker();
    await press(TWINS);
    expect(all("[data-paper-picker] input").map((box) => (box as HTMLInputElement).type)).toEqual(["search"]);
  });

  it("adds a collection or a paper by pressing its name, which leaves the list", async () => {
    await picker();
    await press(TWINS);
    expect(chips()).toEqual(["Digital Twins · 3 papers"]);
    expect(find(TWINS)).toBeNull();
    expect(document.activeElement).toBe(find(SEARCH));
    await press(paper(OVERVIEW));
    expect(document.activeElement).toBe(find(paper(SYNC)));
    await press(paper(FACTORY));
    expect(document.activeElement).toBe(find(paper(SYNC)));
    expect(chips()).toEqual(["Digital Twins · 3 papers", "Digital Twins: Definitions, Distinctions, and a Short Taxonomy", FACTORY]);
    expect(words(find("[data-picker-said]"))).toBe(`${FACTORY} added`);
  });

  it("removes it by its ✕, and puts it back in the list", async () => {
    await picker();
    const before = offered();
    await press(TWINS);
    await press(paper(OVERVIEW));
    const remove = () => all("[data-chip-remove]");
    expect(remove().map((each) => each.getAttribute("aria-label"))).toEqual(["Remove Digital Twins", "Remove Digital Twins: Definitions, Distinctions, and a Short Taxonomy"]);
    await press(remove()[0]!);
    expect(document.activeElement).toBe(remove()[0]);
    expect(words(find("[data-picker-said]"))).toBe("Digital Twins removed");
    await press(remove()[0]!);
    expect([chips(), offered(), document.activeElement]).toEqual([[], before, find(SEARCH)]);
  });

  it("counts each paper once and says how many are in two choices", async () => {
    const { asked } = await picker();
    expect(count()).toBe("Nothing chosen. Ranges need at least 3.");
    await press(TWINS);
    expect(count()).toBe("3 different papers Ranges need at least 3.");
    await press(paper(SYNC));
    expect(count()).toBe("3 different papers One is in more than one of your choices. Ranges need at least 3.");
    await press(paper(OVERVIEW));
    expect(count()).toBe("3 different papers 2 are in more than one of your choices. Ranges need at least 3.");
    await press(all("[data-chip-remove]")[0]!);
    expect(count()).toBe("2 different papers Ranges need at least 3.");
    await press(all("[data-chip-remove]")[0]!);
    expect(count()).toBe("1 paper Ranges need at least 3.");
    await press(TWINS);
    expect(reads(asked, "twins")).toHaveLength(1);
  });

  it("never waits for the count before it can be used", async () => {
    let free: () => void = () => undefined;
    const waiting = new Promise<void>((done) => (free = done));
    await picker(undefined, (path) => (path.includes("collection=twins") ? waiting.then(() => answer(items(null, "twins"))) : undefined));
    await press(TWINS);
    expect(count()).toBe("Counting the papers… Ranges need at least 3.");
    expect((find(MEASURE) as HTMLButtonElement).disabled).toBe(false);
    free();
    await shown();
    expect(count()).toContain("3 different papers");
  });

  it("says when a collection's papers could not be counted, and still measures it", async () => {
    await picker(undefined, (path) => (path.includes("collection=twins") ? answer({ detail: "boom" }, 500) : undefined));
    await press(TWINS);
    expect(count()).toBe("The papers could not be counted. Ranges need at least 3.");
    expect((find(MEASURE) as HTMLButtonElement).disabled).toBe(false);
  });

  it("offers nothing that is not parsed, and says why", async () => {
    const partly = { slug: "part", display: "Partly", papers: 4, parsed: 2 };
    const none = { slug: "none", display: "None", papers: 0, parsed: 0 };
    await picker(undefined, (path) => (path.includes("collections=true") ? answer(collections([partly, none])) : undefined));
    const off = all("[data-pick]:disabled");
    expect(off.map((each) => each.dataset.pick)).toEqual(["collection:part", "collection:none", `paper:${ANOMALY}`, `paper:${INTEROP}`]);
    expect(off.map(words).map((each) => each!.slice(-16))).toEqual([expect.stringContaining("2 not parsed yet"), expect.stringContaining("0 papers"), expect.stringContaining("not parsed yet"), expect.stringContaining("not parsed yet")]);
  });

  it("searches collections and papers from one box, keeping the newest answer", async () => {
    const { asked } = await picker(undefined, (path) => (path.includes("find=") ? answer(items(null, null, ROWS.filter((row) => (path.includes("find=syn") ? row.citekey === SYNC : row.citekey === OVERVIEW)))) : undefined));
    const box = find<HTMLInputElement>(SEARCH);
    await type(box, "operations");
    expect(offered()).toEqual(["collection:twins.operations", `paper:${OVERVIEW}`]);
    box.value = "twin";
    box.dispatchEvent(new Event("input"));
    await type(box, "syn");
    expect(offered()).toEqual([`paper:${SYNC}`]);
    expect(all("[data-paper-picker] h3").map(words)).toEqual(["Papers"]);
    await press(paper(SYNC));
    expect(words(find("[data-picker-none]"))).toBe("Nothing else matches.");
    await type(box, "");
    expect(offered()).toHaveLength(ROWS.length + 1);
    expect(asked("find=")).toHaveLength(3);
  });

  it("shows no failure of a search that was typed over, and submits nothing on Enter", async () => {
    let fail: () => void = () => undefined;
    const late = new Promise<void>((done) => (fail = done)).then(() => answer({ detail: "boom" }, 500));
    await picker(undefined, (path) => (path.includes("find=old") ? late : undefined));
    const box = find<HTMLInputElement>(SEARCH);
    await type(box, "old");
    await type(box, "");
    fail();
    await shown();
    expect(find("[data-paper-picker] [role=alert]")).toBeNull();
    const enter = new KeyboardEvent("keydown", { key: "Enter", cancelable: true });
    box.dispatchEvent(enter);
    expect(enter.defaultPrevented).toBe(true);
  });

  it("takes back a failed search's words once another is asked", async () => {
    await picker(undefined, (path) => (path.includes("find=bad") ? answer({ detail: "boom" }, 500) : undefined));
    const box = find<HTMLInputElement>(SEARCH);
    await type(box, "bad");
    expect(words(find("[data-paper-picker] [role=alert]"))).toContain("could not load");
    await type(box, "good");
    expect(find("[data-paper-picker] [role=alert]")).toBeNull();
    await type(box, "bad");
    await type(box, "");
    expect(find("[data-paper-picker] [role=alert]")).toBeNull();
  });

  it("comes back with its choices when the page is laid out anew, until they are cancelled", async () => {
    const observing = await picker();
    await press(TWINS);
    const frame = find("body [data-tier]");
    for (const width of [390, 1440]) {
      observer.resize(frame, width);
      await shown();
      expect(chips()).toEqual(["Digital Twins · 3 papers"]);
    }
    await press(button("Cancel"));
    expect(document.activeElement).toBe(find("[data-choose-papers]"));
    observer.resize(frame, 390);
    await shown();
    expect(find("[data-paper-picker]")).toBeNull();
    expect(observing.bodies("/api/confirm")).toEqual([]);
  });

  it("shows part of a long list and says so", async () => {
    const many = Array.from({ length: 30 }, (_, at) => ({ ...ROWS[0]!, citekey: `sample_many_${at}` }));
    await picker(undefined, (path) => (path.includes("list=true") ? answer(items(null, null, many)) : undefined));
    expect(offered().filter((each) => each!.startsWith("paper:"))).toHaveLength(20);
    expect(words(find("[data-more-papers]"))).toBe("20 of 30 papers shown. Search to find the others.");
    await press(paper("sample_many_0"));
    expect(offered()).toContain("paper:sample_many_20");
  });

  it("opens with the present choice, and says when single papers are not known", async () => {
    const { bodies } = await picker({ learnt: learnt({ chosen: { collections: [{ name: "Digital Twins", slug: "twins" }], papers: null } }) });
    expect(chips()).toEqual(["Digital Twins · 3 papers"]);
    expect(words(find("[data-picker-unknown]"))).toBe("style.md does not say which single papers were chosen, so add them again.");
    expect(bodies("/api/confirm")).toEqual([]);
  });

  it("keeps Measure off, with the reason, without a choice or with one that cannot be measured", async () => {
    const chosen = { collections: [{ name: "Old one", slug: null }], papers: [ANOMALY, "sample_missing_2020"] };
    await picker({ learnt: learnt({ chosen }) });
    const why = () => [(find(MEASURE) as HTMLButtonElement).disabled, reasonOf(find(MEASURE))];
    const first = () => press(all("[data-chip-remove]")[0]!);
    expect(chips()[0]).toBe("Old one");
    expect(why()).toEqual([true, "Remove Old one: the corpus has no single collection of that name now."]);
    await first();
    expect(why()).toEqual([true, "Remove Lightweight Anomaly Detection over Digital-Twin State Streams: it is not parsed yet."]);
    await first();
    expect(why()).toEqual([true, "Remove sample_missing_2020: it is not in the corpus now."]);
    await first();
    expect(why()).toEqual([true, "Choose a collection or a paper first."]);
    await press(TWINS);
    expect(why()).toEqual([false, null]);
  });

  it("names a chosen collection that has papers not parsed", async () => {
    const chosen = { collections: [{ name: "Digital Twins / Operations", slug: "twins.operations" }], papers: [] };
    await picker({ learnt: learnt({ chosen }) });
    expect(reasonOf(find(MEASURE))).toBe("Remove Digital Twins / Operations: some of its papers are not parsed yet.");
  });

  it("takes at most 64 choices", async () => {
    const keys = Array.from({ length: 66 }, (_, at) => ({ ...ROWS[0]!, citekey: `sample_many_${at}` }));
    await picker({ learnt: learnt({ chosen: { collections: [], papers: keys.map((row) => row.citekey) } }) }, (path) => (path.includes("list=true") ? answer(items(null, null, keys)) : undefined));
    expect(reasonOf(find(MEASURE))).toBe("At most 64 choices can be measured together: remove 2.");
  });

  it("says why the lists could not be read, and measures nothing then", async () => {
    await picker(undefined, (path) => (path.startsWith(`${LEDGER}?`) ? answer({ not: "a ledger" }) : undefined));
    expect(words(find("[data-paper-picker] [role=alert]"))).toContain("cannot read");
    expect(offered()).toEqual([]);
    await type(find<HTMLInputElement>(SEARCH), "x");
    expect(words(find("[data-paper-picker] [role=alert]"))).toContain("cannot read");
  });

  it("takes the focus from nothing that took it as it closed", async () => {
    await picker();
    button("Cancel").click();
    await nextTick();
    const taken = find("[data-screen-heading]");
    taken.tabIndex = -1;
    taken.focus();
    await shown();
    expect(document.activeElement).toBe(taken);
  });

  it("closes without a change on Cancel, and gives the focus back", async () => {
    const { bodies } = await picker();
    await press(TWINS);
    await press(button("Cancel"));
    expect([find("[data-paper-picker]"), document.activeElement, bodies("/api/confirm")]).toEqual([null, find("[data-choose-papers]"), []]);
    await vi.waitFor(() => expect(find("[data-paper-picker]")).toBeNull());
  });
});
