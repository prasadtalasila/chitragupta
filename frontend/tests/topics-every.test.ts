import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { defaults } from "@/topics/query";

import { unmountAll } from "./helpers";
import { chosen, prepare, readout, rows, settled, switchTo, topicsAt } from "./topics-dom";
import { ids, last, STANDARDS, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(prepare);
afterEach(() => unmountAll());

const pair = `pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(STANDARDS)}`;
const EVERY = `${pair}&sel=${encodeURIComponent(TWIN)}&origins=seed&edges=semantic&groups=2&inflation=1.5&ask=path-semantic&q=twin&hops=2&papers=2&many=all&names=0&opened=digital+twin+%2B2`;
const chips = () => [...document.querySelectorAll("[data-topic-toolbar] [data-chip]")].map((chip) => chip.textContent!.trim());

describe("every setting of the topics survives a move between the Table and the Graph from the menu", () => {
  it("keeps the filters and the number drawn", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?${pair}`);
    topics.setOrigin("emergent", false);
    topics.setFamily("overlap", false);
    topics.setPapers(3);
    topics.setMany(20);
    await settled();
    expect(rows().sort()).toEqual([TWIN, STANDARDS].sort());
    await switchTo("graph");
    expect(chips()).toEqual(["Topics: seed or keyword or corroborated", "Links: semantic nearness", "Papers: ≥ 3"]);
    expect(ids().filter((id) => id.startsWith("t:"))).toHaveLength(2);
    expect(topics.settings.many).toBe(20);
    await switchTo("table");
    expect(chips()).toHaveLength(3);
  });

  it.each(["/corpus/topics/table", "/corpus/topics/graph"])("opens a link carrying every setting at %s, and writes the same link back", async (view) => {
    const { topics, router } = await topicsAt(`${view}?${EVERY}`);
    expect(topics.settings).toEqual({
      ...defaults(),
      pins: [TWIN, STANDARDS],
      sel: TWIN,
      origins: ["seed"],
      families: ["semantic"],
      groups: 2,
      inflation: 1.5,
      answer: "path-semantic",
      q: "twin",
      hops: "2",
      papers: 2,
      many: null,
      names: false,
      opened: ["digital twin +2"],
    });
    expect([...document.querySelectorAll("[data-around]")].map((chip) => chip.textContent?.trim())).toEqual([TWIN, STANDARDS]);
    expect(chips()).toEqual(["Steps: 2", "Topics: seed", "Links: semantic nearness", "Papers: ≥ 2"]);
    expect(document.querySelector("[data-answer-card] h3")?.textContent).toBe("Path over semantic nearness");
    if (view === "/corpus/topics/graph") expect(last().nodes().every((node) => node.data("label") === "")).toBe(true);
    else {
      expect(readout()).toContain("Groups: 2");
      expect((document.querySelector("[data-topic-search] input") as HTMLInputElement).value).toBe("twin");
      expect(document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)?.getAttribute("aria-selected")).toBe("true");
    }
    expect(new URLSearchParams(router.currentRoute.value.fullPath.split("?")[1]).toString()).toBe(new URLSearchParams(EVERY).toString());
  });

  it("opens a link between two topics, and the groups with all of them open", async () => {
    await topicsAt(`/corpus/topics/graph?grouped=1&groups=2&opened=*&link=${encodeURIComponent(TWIN)}&link=${encodeURIComponent(STANDARDS)}`);
    expect(chosen()).toBe(`${TWIN} and ${STANDARDS}`);
    expect(last().nodes(".box")).toHaveLength(2);
    expect(last().edges(".selected")).toHaveLength(1);
  });
});
