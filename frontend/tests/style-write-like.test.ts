import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";


import { bufferKey, buffers } from "@/editor/buffers";
import { FACTORY, OVERVIEW, SYNC } from "./corpus-data";
import { held } from "./checks-dom";
import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { ABSENT, DAMAGED, LEARNT_PATH, learnt, NOTE } from "./learnt-style-data";
import { reasonOf } from "./reasons-dom";
import { DRAFT } from "./steps-data";
import { all, chips, find, press, shown, styleAt, tab, words } from "./style-page-dom";

const PAPERS = "&tab=papers";
const ASK = "[data-ask-read]";
const CHOOSE = "[data-choose-papers]";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(unmountAll);

const rows = (where: string) => all(`${where} tbody tr`).map((row) => [...row.children].map((cell) => words(cell)));

describe("the two tabs", () => {
  it("open on Check this draft, and keep the one chosen in the address without a new history entry", async () => {
    const { router } = await styleAt(observer);
    const length = history.length;
    expect(all("[role=tab]").map(words)).toEqual(["Check this draft", "Papers to write like"]);
    expect(tab("Check this draft").getAttribute("aria-selected")).toBe("true");
    tab("Papers to write like").dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
    await shown();
    expect(router.currentRoute.value.query).toMatchObject({ step: "style", tab: "papers" });
    expect(find("[data-write-like]")).not.toBeNull();
    tab("Check this draft").dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
    await shown();
    expect(router.currentRoute.value.query).toEqual({ step: "style" });
    expect(history.length).toBe(length);
  });

  it.each(["style-notes", "style-sample"])("open on the papers from an old link to %s", async (id) => {
    const { router } = await styleAt(observer, {}, "");
    await router.push(`/drafts/dt-overview/survey?step=${id}`);
    await shown();
    expect(router.currentRoute.value.query).toEqual({ step: "style", tab: "papers" });
    expect(find("[data-write-like]")).not.toBeNull();
  });
});

describe("Papers to write like", () => {
  it("shows what the code measured, what the agent saw and what clashes, on the second", async () => {
    await styleAt(observer, {}, PAPERS);
    expect(words(find("[data-style-source]"))).toBe("Digital Twins collection · 3 papers");
    expect(rows("[data-measured]")).toEqual([
      ["Average sentence length", "18.2 to 24.6 words"],
      ["Passive sentences", "Too few papers: 2 of 3 gave a value"],
      ["Longest sentence", "41 to 63 words"],
      ["Most uses of “we” in one paragraph", "2"],
      ["Heading case", "The papers differ: sentence x2, title x1"],
    ]);
    expect(words(find("[data-range-needs]"))).toBe("A range needs at least 3 papers that give a value.");
    expect(rows("[data-observed]").map(([pattern]) => pattern)).toEqual(["Opens each section with the problem, then the approach", "Ends on cost."]);
    expect(rows("[data-observed]")[1]![1]).toBe("not named");
    expect(words(find("[data-observed] summary"))).toBe("2 papers");
    expect(all("[data-observed] li").map(words)).toEqual([`Digital Twins: Definitions, Distinctions, and a Short Taxonomy ${OVERVIEW}`, FACTORY]);
    expect(all("[data-clashes] li").map(words)).toEqual([
      "Longest sentence: the standard wins. §9, sentence length is not checked mechanically",
      "Related work in date order: the standard wins. §11, by theme",
    ]);
    expectFolded();
  });

  it("counts the paper notes that are up to date, out of date and missing, and shows one", async () => {
    const { asked } = await styleAt(observer, {}, PAPERS);
    expect(words(find("[data-notes] summary"))).toBe("Notes: 1 up to date · 1 out of date · 1 missing");
    expect(all("[data-note]").map((row) => words(row.querySelector("[data-note-state]")))).toEqual(["up to date", "out of date", "missing"]);
    expect(find(`[data-note="${FACTORY}"] button`)).toBeNull();
    const read = find(`[data-note="${SYNC}"] button`);
    await press(read);
    expect(asked(NOTE)).toEqual([`${NOTE}citekey=${SYNC}`]);
    expect(find("[data-note-text]").textContent).toContain("It opens on the problem.");
    expect([words(read), read.getAttribute("aria-expanded")]).toEqual(["Hide the note", "true"]);
    await press(read);
    expect(find("[data-note-text]")).toBeNull();
  });

  it("says why a note cannot be read, and shows only the last one asked for", async () => {
    const { fetcher, plan } = await styleAt(observer, { refused: { [NOTE]: { status: 400, reason: "refused", message: "No such note." } } }, PAPERS);
    await press(find(`[data-note="${SYNC}"] button`));
    expect(words(find("[data-notes] [role=alert]"))).toBe("No such note.");
    plan.refused = {};
    const release = held(fetcher as never, `${NOTE}citekey=${SYNC}`);
    await press(find(`[data-note="${SYNC}"] button`));
    await press(find(`[data-note="${SYNC}"] button`));
    await press(find(`[data-note="${OVERVIEW}"] button`));
    release();
    await shown();
    expect(find("[data-note-text]").textContent).toContain(OVERVIEW);
    const refuse = held(fetcher as never, `${NOTE}citekey=${SYNC}`);
    await press(find(`[data-note="${SYNC}"] button`));
    await press(find(`[data-note="${OVERVIEW}"] button`));
    plan.refused = { [`${NOTE}citekey=${SYNC}`]: { status: 400, reason: "refused", message: "No such note." } };
    refuse();
    await shown();
    expect([find("[data-note-text]").textContent!.includes(OVERVIEW), find("[data-notes] [role=alert]")]).toEqual([true, null]);
  });

  it("names several choices, and says so when style.md does not name the single papers", async () => {
    const mixed = { collections: [{ name: "Digital Twins", slug: "twins" }, { name: "Field studies", slug: "field" }], papers: [SYNC] };
    const { plan, router } = await styleAt(observer, { learnt: learnt({ chosen: mixed }) }, PAPERS);
    expect(words(find("[data-style-source]"))).toBe("Digital Twins collection, Field studies collection, 1 single paper · 3 papers in all");
    for (const [chosen, said] of [
      [{ collections: [], papers: [SYNC, OVERVIEW] }, "2 single papers · 3 papers in all"],
      [{ collections: [], papers: null }, 'collection "Digital Twins" (3 papers)'],
    ] as const) {
      plan.learnt = learnt({ chosen: chosen as never });
      await router.push("/drafts/dt-overview/survey?step=style");
      await shown();
      await router.push("/drafts/dt-overview/survey?step=style&tab=papers");
      await shown();
      expect(words(find("[data-style-source]"))).toBe(said);
    }
  });

  it("shows the lines it cannot read and the wording copied, each with what to do", async () => {
    await styleAt(observer, { learnt: learnt({ unreadable: ["style.md line 39: expected a conflict field, got '  order'."], copied: { [OVERVIEW]: ["a run of eight words from the paper itself"] } }) }, PAPERS);
    expect(words(find("[data-unreadable]"))).toContain("style.md line 39: expected a conflict field");
    expect(words(find("[data-unreadable]"))).toContain("Put each field on one line");
    expect(find("[data-unreadable] a").getAttribute("href")).toContain("/-/dossier/style.md");
    expect(words(find("[data-copied]"))).toContain("a run of eight words from the paper itself");
    expect(words(find("[data-copied]"))).toContain("in your own words");
    expect(all("[data-measured] tbody tr")).toHaveLength(5);
  });

  it("offers no choice before style.md is read, and says so", async () => {
    const { router, fetcher } = await styleAt(observer);
    const release = held(fetcher as never, `${LEARNT_PATH}draft=${encodeURIComponent(DRAFT)}`);
    await router.push("/drafts/dt-overview/survey?step=style&tab=papers");
    await shown();
    expect([find(CHOOSE).getAttribute("aria-disabled"), reasonOf(find(CHOOSE))]).toEqual(["true", "Reading style.md…"]);
    await press(CHOOSE);
    expect(find("[data-paper-picker]")).toBeNull();
    release();
    await shown();
    await press(CHOOSE);
    expect(chips()).toEqual(["Digital Twins · 3 papers"]);
  });

  it.each([[ABSENT], [DAMAGED]])("keeps the newest of two answers, whatever the older one says", async (older) => {
    const { fetcher, agent, plan } = await styleAt(observer, {}, PAPERS);
    const read = `${LEARNT_PATH}draft=${encodeURIComponent(DRAFT)}`;
    const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => Promise<unknown>;
    let release: () => void = () => undefined;
    let reads = 0;
    fetcher.mockImplementation(((path: string, init?: RequestInit) => (path === read && reads++ === 0 ? new Promise<void>((free) => (release = free)).then(() => ((plan.learnt = older), answered(path, init))) : answered(path, init))) as never);
    for (let turn = 0; turn < 2; turn += 1) {
      agent.running = true;
      await shown();
      agent.running = false;
      await shown();
    }
    release();
    await shown();
    expect([reads, rows("[data-measured]").length, find("[data-write-like] [role=alert]")]).toEqual([2, 5, null]);
  });

  it("asks for papers when none were chosen yet", async () => {
    await styleAt(observer, { learnt: ABSENT }, PAPERS);
    expect(words(find("[data-no-papers]"))).toContain("No papers are chosen yet.");
    expect([find("[data-measured]"), find(ASK), find("[data-write-like] [role=alert]")]).toEqual([null, null, null]);
    await press(CHOOSE);
    expect(find("[data-paper-picker]")).not.toBeNull();
    expect(all("[data-chip]")).toEqual([]);
  });

  it("shows a damaged file in the core's words, with the picker still usable", async () => {
    await styleAt(observer, { learnt: DAMAGED }, PAPERS);
    expect(words(find("[data-write-like] [role=alert]"))).toBe(DAMAGED.message);
    expect(find("[data-write-like] a").getAttribute("href")).toContain("/-/dossier/style.md");
    await press(CHOOSE);
    expect(find("[data-paper-picker]")).not.toBeNull();
  });

  it("says that nothing was seen and nothing clashes", async () => {
    await styleAt(observer, { learnt: learnt({ observed: [], conflicts: [] }) }, PAPERS);
    expect(words(find("[data-observed-none]"))).toBe("No patterns yet: the agent writes them after it has read the papers.");
    expect(words(find("[data-clashes]"))).toContain("Nothing clashes.");
  });
});

describe("Ask the agent to read them", () => {
  it("puts the request in the Agent box and does not send it", async () => {
    const { agent, asked } = await styleAt(observer, {}, PAPERS, DRAFT);
    expect(find(ASK).className).toContain("bg-primary");
    await press(ASK);
    await new Promise((done) => requestAnimationFrame(done));
    await shown();
    expect(agent.draftText).toContain(DRAFT);
    expect(agent.draftText).toContain("steps 1 and 2 of docs/writing-standards/styles/learnt-style.md");
    expect(agent.draftText).toContain("Observed");
    expect(asked("/api/agent/prompt")).toEqual([]);
    const once = agent.draftText;
    await press(ASK);
    expect(agent.draftText).toBe(once);
  });

  it("says the draft must be handed over first when the agent does not hold it", async () => {
    const { agent } = await styleAt(observer, {}, PAPERS);
    const claim = vi.spyOn(agent, "claim").mockResolvedValue(null as never);
    expect([(find(ASK) as HTMLButtonElement).disabled, reasonOf(find(ASK))]).toEqual([true, "The agent writes in this draft's dossier, so hand it the draft first."]);
    await press("[data-style-hand]");
    expect(claim).toHaveBeenCalledWith(DRAFT);
    agent.$patch({ session: { ...agent.session, binding: { draft: DRAFT } } as never });
    await shown();
    expect([(find(ASK) as HTMLButtonElement).disabled, reasonOf(find(ASK)), find("[data-style-hand]")]).toEqual([false, null, null]);
  });

  it("asks to save the unsaved files first, and hands nothing over when that is closed", async () => {
    const { agent } = await styleAt(observer, {}, PAPERS);
    const claim = vi.spyOn(agent, "claim");
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await press("[data-style-hand]");
    await vi.waitFor(() => expect(words(find("[data-unsaved-file]"))).toBe("scope.md"));
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await shown();
    expect([find("[role=dialog]"), claim.mock.calls.length]).toEqual([null, 0]);
    buffers.clear();
  });

  it("asks before it takes the agent from another draft", async () => {
    const { agent } = await styleAt(observer, {}, PAPERS, "content/drafts/dt-overview/other.md");
    const claim = vi.spyOn(agent, "claim").mockResolvedValue({ code: "409" } as never);
    await press("[data-style-hand]");
    expect(claim).not.toHaveBeenCalled();
    await press(all("[role=dialog] button").find((found) => words(found) === "Cancel")!);
    expect(find("[data-move-grant]")).toBeNull();
    await press("[data-style-hand]");
    await press("[data-move-grant]");
    expect(claim).toHaveBeenCalledWith(DRAFT);
    expect(find("[data-write-like] [role=alert]")).not.toBeNull();
  });

  it("waits for an agent, and says so", async () => {
    const { agent } = await styleAt(observer, {}, PAPERS);
    agent.$patch({ session: null });
    await shown();
    expect([reasonOf(find(ASK)), find("[data-style-hand]")]).toEqual(["The agent is not connected.", null]);
  });

  it("is quieter once every note is up to date and the patterns are written", async () => {
    await styleAt(observer, { learnt: learnt({ note_states: { [OVERVIEW]: "fresh" } }) }, PAPERS, DRAFT);
    expect(find(ASK).className).not.toContain("bg-primary");
    expect((find(ASK) as HTMLButtonElement).disabled).toBe(false);
  });

  it("reads the page again once the agent's turn ends", async () => {
    const { agent, plan, asked } = await styleAt(observer, { learnt: learnt({ observed: [] }) }, PAPERS, DRAFT);
    const before = asked(LEARNT_PATH).length;
    agent.running = true;
    await shown();
    expect(asked(LEARNT_PATH)).toHaveLength(before);
    plan.learnt = learnt();
    agent.running = false;
    await shown();
    expect(rows("[data-observed]")).toHaveLength(2);
  });
});
