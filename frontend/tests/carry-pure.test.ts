import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

import { applyCarry, getCarryTargets, listCarries, planCarry, undoCarry } from "@/api/carry";
import { answerOf, blockCount, HELD, moveHeld, nameOf, placed, ROLLING, summary, unsaved, WRITING } from "@/carry/labels";
import { bufferKey, buffers } from "@/editor/buffers";
import { useCarryStore } from "@/stores/carry";

import { withToken } from "./agent-server";
import { bodies, CHAPTER, carried, listed, ONE, plan, server, SURVEY, targets, TEXT, undone } from "./carry-data";

beforeEach(() => {
  setActivePinia(createPinia());
  withToken();
  buffers.clear();
});

describe("the carry's words", () => {
  it("names a flag's answer, a file, a position and the blocks of a text", () => {
    expect(answerOf("--on-duplicate-figure")).toBe("on_duplicate_figure");
    expect(nameOf(CHAPTER)).toBe("staleness-chapter.md");
    expect([placed({ kind: "end", heading: null, line: 1 }), placed({ kind: "after", heading: "3.1", line: 1 })]).toEqual(["at the end", "after “3.1”"]);
    expect(blockCount(TEXT)).toBe(3);
  });

  it("sums up what travelled, leaving out a figure the target already shows and counts it never had", () => {
    expect(summary(plan())).toBe("3 blocks · 1 figure marker · 2 citekeys · 1 paper reopened · citations checked");
    const one = plan({ text: "One.\n", citekeys: [plan().citekeys[0]!], reopened: [], files: [{ kind: "figure", ref: "a", action: "dropped", target: "a" }, { kind: "image", ref: "b", action: "copied", target: "b" }] });
    expect(summary(one)).toBe("1 block · 1 citekey · citations checked");
    expect(summary(plan({ files: [1, 2].map((n) => ({ kind: "figure", ref: `f${n}`, action: "copied", target: `f${n}` })), reopened: [...plan().reopened, ...plan().reopened] }))).toContain("2 figure markers · 2 citekeys · 2 papers reopened");
    expect(summary(plan({ files: [{ kind: "figure", ref: "c", action: "omitted", target: "c" }] }))).not.toContain("figure");
  });

  it("tells a draft with text an editor kept unsaved", () => {
    buffers.set(bufferKey(CHAPTER), { text: "x", expect: "e" });
    expect([unsaved(CHAPTER), unsaved(SURVEY)]).toEqual([true, false]);
  });

  it("says why Move waits on a handed-over draft: rolling back, working, or only held", () => {
    const idle = { running: false, background: false, waiting: false, rolling: false };
    expect(moveHeld(idle)).toBe(HELD);
    expect(HELD).toBe("The agent may write this draft. Take it back first (Agent writes ▾ › Take back).");
    expect([{ running: true }, { background: true }, { waiting: true }].map((found) => moveHeld({ ...idle, ...found }))).toEqual([WRITING, WRITING, WRITING]);
    expect(moveHeld({ ...idle, running: true, rolling: true })).toBe(ROLLING);
  });
});

describe("the carry routes", () => {
  it("asks for the targets and the list by the draft, and posts the plan, apply and Undo with the answers flattened", async () => {
    const fetcher = server({
      "/api/draft/carry/targets": [{ body: targets() }],
      "/api/draft/carry/plan": [{ body: plan() }],
      "/api/draft/carry/apply": [{ body: carried() }],
      "/api/draft/carry/list": [{ body: { draft: CHAPTER, carries: [listed()], unfinished: [] } }],
      "/api/draft/carry/undo": [{ body: undone() }],
    });
    expect((await getCarryTargets(SURVEY)).targets).toHaveLength(2);
    const body = { source: SURVEY, target: CHAPTER, section: ONE, end: true, move: false, answers: { on_clash: "omit" }, refs: {} };
    expect((await planCarry(body)).citations).toBe(6);
    expect((await applyCarry(body, { expect: { [CHAPTER]: "b".repeat(64) }, plan_digest: "c".repeat(64) })).carry).toBe("20261214-101500-ab12");
    expect((await listCarries(CHAPTER)).carries[0]!.id).toBe("20261214-101500-ab12");
    expect((await undoCarry(CHAPTER, "20261214-101500-ab12")).restored).toEqual([CHAPTER]);
    expect(fetcher.mock.calls[0]![0]).toBe(`/api/draft/carry/targets?${new URLSearchParams({ draft: SURVEY })}`);
    expect(bodies(fetcher, "/api/draft/carry/plan")).toEqual([{ source: SURVEY, target: CHAPTER, section: ONE, end: true, move: false, on_clash: "omit", refs: {} }]);
    expect(bodies(fetcher, "/api/draft/carry/apply")[0]!.expect).toEqual({ [CHAPTER]: "b".repeat(64) });
    expect(bodies(fetcher, "/api/draft/carry/undo")).toEqual([{ draft: CHAPTER, carry: "20261214-101500-ab12" }]);
  });
});

describe("the carry store", () => {
  it("holds the last carry and its target's chip until Undo, Close or the next save", () => {
    const store = useCarryStore();
    store.carried(carried());
    expect([store.result?.carry, store.chips[CHAPTER]]).toEqual(["20261214-101500-ab12", { carry: "20261214-101500-ab12", line: 90 }]);
    store.undone(CHAPTER, "another");
    expect(store.result).not.toBeNull();
    store.close();
    expect([store.result, store.chips[CHAPTER]?.line]).toEqual([null, 90]);
    store.saved(CHAPTER);
    expect(store.chips[CHAPTER]).toBeUndefined();
    store.carried(carried());
    store.undone(CHAPTER, "20261214-101500-ab12");
    expect([store.result, store.chips[CHAPTER]]).toEqual([null, undefined]);
  });
});
