import { readFileSync } from "node:fs";
import path from "node:path";

import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import MarkedText from "@/search/MarkedText.vue";
import { collect, matches, segments, type Span } from "@/search/matches";

interface Case {
  name: string;
  text: string;
  terms: string[];
  spans: Span[];
}

const CASES: Case[] = JSON.parse(readFileSync(path.resolve(__dirname, "..", "..", "tests", "fixtures", "search_match_cases.json"), "utf8"));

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

  it("keeps its spans on the text after an İ, whose lower case is two code units long", () => {
    const text = "İzmir hosts a twin, and the TWIN runs.";
    const spans = matches(text, ["twin"]);
    expect(spans.map(([start, end]) => text.slice(start, end))).toEqual(["twin", "TWIN"]);
    expect(matches("İİ twin", ["twin"])).toEqual([[3, 7]]);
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

function took(work: () => void): number {
  const start = performance.now();
  work();
  return performance.now() - start;
}

const PROSE = "The model keeps its estimate close to the measured plant by correcting it on every sample, and a fault shows as a drift.";

function prose(index: number): string {
  const words = [index % 10 === 0 && "twin", index % 25 === 0 && "asset", index % 50 === 0 && "state"].filter(Boolean).join(" ");
  return `${index} ${words} ${PROSE} ${PROSE}`;
}

describe("marking time (C3)", () => {
  it("marks the largest paper's 20,297 passages for three terms in less than three plain passes over their text", () => {
    const slots = Array.from({ length: 20_297 }, (_, index) => [index, prose(index)] as const);
    expect(slots.reduce((total, [, text]) => total + text.length, 0)).toBeGreaterThan(3_100_000);
    let marks = collect(slots, ["twin", "asset", "state"]);
    expect(marks.order).toHaveLength(2030 + 812 + 406);
    const [marking, plain]: [number[], number[]] = [[], []];
    let found = 0;
    for (let round = 0; round < 15; round += 1) {
      marking.push(took(() => (marks = collect(slots, ["twin", "asset", "state"]))));
      plain.push(took(() => slots.forEach(([, text]) => (found += [...text.toLowerCase().matchAll(/\b(?:twin|asset|state)\b/g)].length))));
    }
    expect(found).toBe(15 * marks.order.length);
    expect(Math.min(...marking) / Math.min(...plain)).toBeLessThan(3);
  });
});
