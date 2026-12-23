import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

import type { PaperPayload } from "@/api/generated/api/paper";
import { marksLine, stepLine } from "@/search/words";
import { useMarksStore } from "@/stores/marks";
import { usePaperStore } from "@/stores/paper";

const OVERVIEW = "sample_dt_overview_2024";
const SYNC = "sample_dt_sync_2023";

function show(citekey: string, texts: readonly string[]) {
  const payload: PaperPayload = { citekey, title: null, status: "parsed", source: "docling", reason: null, passages: texts.map((text) => ({ page: 1, label: "text", text, quotable: true })) };
  const paper = usePaperStore();
  paper.entries[citekey] = { state: "ready", payload, problem: null };
  paper.shown = citekey;
  return paper;
}

beforeEach(() => setActivePinia(createPinia()));

describe("the marks' words", () => {
  it("counts marks and names a step", () => {
    expect([marksLine(0), marksLine(1), marksLine(14)]).toEqual(["0 matches", "1 match", "14 matches"]);
    expect([stepLine(2, 14), stepLine(null, 0)]).toEqual(["Match 3 of 14 in the paper", "No match in the paper"]);
  });
});

describe("the marks store", () => {
  it("marks, counts and steps nothing without words", () => {
    show(OVERVIEW, ["a twin"]);
    const marks = useMarksStore();
    expect([marks.active, marks.count, marks.marksAt(0), marks.step(1)]).toEqual([false, null, { spans: [], current: null }, null]);
  });

  it("marks every passage of the shown paper, rendered or not", () => {
    show(OVERVIEW, Array.from({ length: 500 }, (_, at) => (at % 100 === 99 ? `twin ${at}` : `passage ${at}`)));
    const marks = useMarksStore();
    marks.show(["twin"]);
    expect([marks.count, marks.marksAt(499), marks.marksAt(0).spans]).toEqual([5, { spans: [[0, 4]], current: null }, []]);
    marks.clear();
    expect([marks.active, marks.count]).toEqual([false, null]);
  });

  it("goes through the marks in passage order, then offset, wrapping both ways", () => {
    show(OVERVIEW, ["twin and twin", "none", "a twin"]);
    const marks = useMarksStore();
    marks.show(["twin"]);
    expect([1, 1, 1, 1].map(() => marks.step(1)?.slot)).toEqual([0, 0, 2, 0]);
    expect(marks.marksAt(0)).toEqual({ spans: [[0, 4], [9, 13]], current: 0 });
    expect(marks.step(-1)).toEqual({ slot: 2, line: "Match 3 of 3 in the paper" });
    expect([marks.marksAt(2).current, marks.marksAt(0).current]).toEqual([0, null]);
  });

  it("starts from the last match going back, and says when there is none", () => {
    show(OVERVIEW, ["twin", "twin"]);
    const marks = useMarksStore();
    marks.show(["twin"]);
    expect(marks.step(-1)?.slot).toBe(1);
    marks.show(["zebra"]);
    expect(marks.step(1)).toEqual({ slot: null, line: "No match in the paper" });
  });

  it("starts again on new words, another paper, or a paper grown shorter", () => {
    const paper = show(OVERVIEW, ["twin", "twin"]);
    const marks = useMarksStore();
    marks.show(["twin"]);
    marks.step(1);
    marks.step(1);
    show(SYNC, ["twin"]);
    expect(marks.marksAt(0).current).toBeNull();
    paper.shown = OVERVIEW;
    marks.step(1);
    marks.step(1);
    paper.entries[OVERVIEW]!.payload!.passages.pop();
    expect(marks.step(1)?.slot).toBe(0);
    marks.show(["twin"]);
    expect(marks.marksAt(0).current).toBeNull();
  });

  it("follows the paper the reader shows, and stops when it closes", () => {
    const paper = show(OVERVIEW, ["twin"]);
    show(SYNC, ["twin twin"]);
    const marks = useMarksStore();
    marks.show(["twin"]);
    paper.close(OVERVIEW);
    expect([paper.shown, marks.count]).toEqual([SYNC, 2]);
    paper.close(SYNC);
    expect(marks.count).toBeNull();
  });

  it("counts nothing while no paper is shown", () => {
    const marks = useMarksStore();
    marks.show(["twin"]);
    expect([marks.count, marks.step(1)?.line]).toEqual([null, "No match in the paper"]);
  });
});
