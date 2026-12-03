import { readFileSync } from "node:fs";
import path from "node:path";

import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import type { Item } from "@/agent/reduce";
import MarkedText from "@/search/MarkedText.vue";
import { collect, itemMarker, itemTexts, matches, segments, type Span } from "@/search/matches";

interface Case {
  name: string;
  text: string;
  terms: string[];
  spans: Span[];
}

const CASES: Case[] = JSON.parse(readFileSync(path.resolve(__dirname, "..", "..", "tests", "fixtures", "search_match_cases.json"), "utf8"));

function item(key: number, fields: Record<string, unknown>): Item {
  return { key, agent: null, ...fields } as Item;
}

describe("matches", () => {
  it.each(CASES.map((found) => [found.name, found] as const))("marks the core's spans: %s", (_, found) => {
    expect(matches(found.text, found.terms)).toEqual(found.spans);
  });

  it("covers every case the shared file names, the empty ones included", () => {
    expect(CASES.map((found) => found.name)).toEqual(expect.arrayContaining(["no terms", "empty text"]));
  });

  it("matches a term literally, never as a pattern", () => {
    expect(matches("c++ and c", ["c++"])).toEqual([[0, 3]]);
    expect(matches("axb", ["a.b"])).toEqual([]);
  });

  it("ignores an empty term", () => {
    expect(matches("a twin", ["", "twin"])).toEqual([[2, 6]]);
  });

  it("gives the same spans for the same terms asked again, and new ones for new terms", () => {
    const terms = ["twin"];
    expect(matches("twin twin", terms)).toEqual([[0, 4], [5, 9]]);
    expect(matches("twin twin", terms)).toEqual([[0, 4], [5, 9]]);
    expect(matches("twin twin", ["twins"])).toEqual([]);
  });
});

describe("segments", () => {
  it("splits text into plain runs and marks, flagging the current one", () => {
    expect(segments("a twin and a twin", [[2, 6], [13, 17]], 1)).toEqual([
      { text: "a ", mark: false, current: false },
      { text: "twin", mark: true, current: false },
      { text: " and a ", mark: false, current: false },
      { text: "twin", mark: true, current: true },
    ]);
  });

  it("gives the text alone when nothing is marked, and nothing for empty text", () => {
    expect(segments("plain", [], null)).toEqual([{ text: "plain", mark: false, current: false }]);
    expect(segments("", [], null)).toEqual([]);
  });

  it("marks text that starts and ends with a match", () => {
    expect(segments("twin", [[0, 4]], null)).toEqual([{ text: "twin", mark: true, current: false }]);
  });
});

describe("collect", () => {
  it("keeps each slot's spans and every match in slot order, then offset", () => {
    const marks = collect(
      [
        [0, "twin and twin"],
        [1, "nothing"],
        [2, "a twin"],
      ],
      ["twin"],
    );
    expect([...marks.spans.entries()]).toEqual([
      [0, [[0, 4], [9, 13]]],
      [2, [[2, 6]]],
    ]);
    expect(marks.order).toEqual([
      [0, 0],
      [0, 1],
      [2, 0],
    ]);
  });

  it("marks nothing without terms", () => {
    expect(collect([[0, "twin"]], []).order).toEqual([]);
  });
});

describe("itemTexts", () => {
  it("names the words of each kind of item a search can mark, and none of the page's own", () => {
    expect(itemTexts(item(1, { kind: "prompt", turn: 1, text: "ask" }))).toEqual(["ask"]);
    expect(itemTexts(item(2, { kind: "text", text: "reply", open: false }))).toEqual(["reply"]);
    expect(itemTexts(item(3, { kind: "command", call: "c", tool: "Bash", subject: "ls", result: null }))).toEqual(["ls", ""]);
    const done = { ok: true, output: "out", truncated: false };
    expect(itemTexts(item(4, { kind: "command", call: "c", tool: "Bash", subject: "ls", result: done }))).toEqual(["ls", "out"]);
    expect(itemTexts(item(5, { kind: "refusal", subject: "rm", message: "no", by: "guard" }))).toEqual(["rm", "no"]);
    expect(itemTexts(item(6, { kind: "error", message: "broke" }))).toEqual(["broke"]);
    expect(itemTexts(item(7, { kind: "answered", text: "You allowed this once." }))).toEqual([]);
    expect(itemTexts(item(8, { kind: "end", stop: "done" }))).toEqual([]);
  });
});

describe("itemMarker", () => {
  it("keys each field's spans by item and field, in conversation order", () => {
    const mark = itemMarker();
    const items = [
      item(1, { kind: "prompt", turn: 1, text: "sync now" }),
      item(2, { kind: "command", call: "c", tool: "Bash", subject: "sync", result: { ok: true, output: "a sync", truncated: false } }),
    ];
    const marks = mark(items, ["sync"]);
    expect([...marks.spans.entries()]).toEqual([
      ["1:0", [[0, 4]]],
      ["2:0", [[0, 4]]],
      ["2:1", [[2, 6]]],
    ]);
    expect(marks.order).toEqual([
      ["1:0", 0],
      ["2:0", 0],
      ["2:1", 0],
    ]);
  });

  it("matches again only the item whose text grew, so a streamed delta costs one item", () => {
    const find = vi.fn(matches);
    const mark = itemMarker(find);
    const terms = ["sync"];
    const items = [item(1, { kind: "prompt", turn: 1, text: "sync" }), item(2, { kind: "text", text: "a sy", open: true })];
    mark(items, terms);
    expect(find).toHaveBeenCalledTimes(2);
    (items[1] as { text: string }).text += "nc";
    const marks = mark(items, terms);
    expect(find).toHaveBeenCalledTimes(3);
    expect(find).toHaveBeenLastCalledWith("a sync", terms);
    expect(marks.order).toEqual([
      ["1:0", 0],
      ["2:0", 0],
    ]);
    mark(items, ["a"]);
    expect(find).toHaveBeenCalledTimes(5);
  });

  it("matches again a command item whose result arrived", () => {
    const find = vi.fn(matches);
    const mark = itemMarker(find);
    const terms = ["sync"];
    const command = item(1, { kind: "command", call: "c", tool: "Bash", subject: "ls", result: null });
    mark([command], terms);
    (command as { result: unknown }).result = { ok: true, output: "sync", truncated: false };
    expect(mark([command], terms).order).toEqual([["1:1", 0]]);
  });

  it("marks nothing, and matches nothing, without terms", () => {
    const find = vi.fn(matches);
    expect(itemMarker(find)([item(1, { kind: "prompt", turn: 1, text: "sync" })], []).order).toEqual([]);
    expect(find).not.toHaveBeenCalled();
  });
});

describe("MarkedText", () => {
  it("renders each mark as an element around text, so text holding markup stays text", () => {
    const text = "<b>twin</b> & <i>twin</i>";
    const wrapper = mount({ components: { MarkedText }, data: () => ({ text, spans: matches(text, ["twin"]) }), template: '<p><MarkedText :text="text" :spans="spans" :current="1" /></p>' });
    const found = wrapper.findAll("mark");
    expect(found.map((mark) => mark.text())).toEqual(["twin", "twin"]);
    expect(found.map((mark) => mark.attributes("aria-current"))).toEqual([undefined, "true"]);
    expect(wrapper.find("b").exists()).toBe(false);
    expect(wrapper.text()).toBe(text);
  });

  it("renders plain text with no spans", () => {
    const wrapper = mount({ components: { MarkedText }, template: '<p><MarkedText text="a < b" /></p>' });
    expect([wrapper.text(), wrapper.findAll("mark")]).toEqual(["a < b", []]);
  });
});

function best(times: number, work: () => void): number {
  return Math.min(
    ...Array.from({ length: times }, () => {
      const start = performance.now();
      work();
      return performance.now() - start;
    }),
  );
}

const PROSE = "The model keeps its estimate close to the measured plant by correcting it on every sample, and a fault shows as a drift.";

function prose(index: number): string {
  const words = [index % 10 === 0 && "twin", index % 25 === 0 && "asset", index % 50 === 0 && "state"].filter(Boolean).join(" ");
  return `${index} ${words} ${PROSE} ${PROSE}`;
}

describe("marking time (C3)", () => {
  it("marks the largest paper's 20,297 passages for three terms inside 50 ms", () => {
    const slots = Array.from({ length: 20_297 }, (_, index) => [index, prose(index)] as const);
    expect(slots.reduce((total, [, text]) => total + text.length, 0)).toBeGreaterThan(3_100_000);
    let marks = collect(slots, ["twin", "asset", "state"]);
    expect(marks.order).toHaveLength(2030 + 812 + 406);
    expect(best(3, () => (marks = collect(slots, ["twin", "asset", "state"])))).toBeLessThan(50);
  });

  it("marks one streamed delta in a 200-item conversation inside 2 ms", () => {
    const mark = itemMarker();
    const terms = ["twin", "asset", "state"];
    const items = Array.from({ length: 200 }, (_, index) => item(index, { kind: "text", text: prose(index).repeat(3), open: false }));
    const streaming = items[199] as { text: string };
    expect(mark(items, terms).order).toHaveLength(60 + 24 + 12);
    expect(
      best(5, () => {
        streaming.text += "twin ";
        mark(items, terms);
      }),
    ).toBeLessThan(2);
  });
});
