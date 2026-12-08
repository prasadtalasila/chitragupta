import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { click, prepare, readout, rows, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, FACTORY, last, STANDARDS, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

async function choose(picker: string, value: string, on: boolean) {
  await click(document.querySelector(`[data-picker="${picker}"]`) as HTMLElement);
  const box = document.querySelector(`[data-choice="${value}"]`) as HTMLInputElement;
  box.checked = on;
  box.dispatchEvent(new Event("change", { bubbles: true }));
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await settled();
}

function summary(picker: string): string {
  return document.querySelector(`[data-picker="${picker}"]`)?.textContent ?? "";
}

const pair = `pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(STANDARDS)}`;
const EVERY = `${pair}&sel=${encodeURIComponent(TWIN)}&paper=${FACTORY}&origins=seed&edges=semantic&groups=2&inflation=1.5&ask=path-semantic&q=twin&hops=1&open=${encodeURIComponent(TWIN)}&open=${encodeURIComponent(ANOMALY)}`;

describe("every setting survives a move between the Table and the Graph from the menu (continued)", () => {
  it("keeps the Nodes choice", async () => {
    await topicsAt();
    await choose("Nodes", "emergent", false);
    await switchTo("graph");
    expect(summary("Nodes")).toBe("Nodes: all but emergent");
    expect(last().ids().some((id) => id.startsWith("t:topic-") || id.includes("topic-0"))).toBe(false);
    await choose("Nodes", "emergent", true);
    await choose("Nodes", "seed", false);
    await switchTo("table");
    expect(summary("Nodes")).toBe("Nodes: all but seed");
    expect(rows()).toEqual(["topic-0", "topic-1"]);
  });

  it("keeps the Edges choice", async () => {
    await topicsAt(`/corpus/topics/table?${pair}`);
    await choose("Edges", "overlap", false);
    await switchTo("graph");
    expect(summary("Edges")).toBe("Edges: semantically near only");
    expect(document.querySelector('[data-ask="path-overlap"]')).toBeNull();
    await choose("Edges", "overlap", true);
    await choose("Edges", "semantic", false);
    await switchTo("table");
    expect(summary("Edges")).toBe("Edges: shares papers only");
    expect(document.querySelector('[data-ask="path-semantic"]')).toBeNull();
  });

  it("keeps the opened topics and the selected paper", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    await click(document.querySelector("[data-open-papers]") as HTMLElement);
    await switchTo("graph");
    expect(last().ids()).toContain(`p:${FACTORY}`);
    last().emit("tap", last().node(`p:${FACTORY}`));
    last().emit("dbltap", last().node(`t:${TWIN}`));
    await settled();
    await switchTo("table");
    expect(topics.settings.open).toEqual([]);
    expect(document.querySelector("[data-paper-card] h3")?.textContent).toBe(FACTORY);
  });

  it.each(["/corpus/topics/table", "/corpus/topics/graph"])("opens a link carrying every setting at %s, and writes the same link back", async (view) => {
    const { topics, router } = await topicsAt(`${view}?${EVERY}`);
    expect(topics.settings).toEqual({
      pins: [TWIN, STANDARDS],
      sel: TWIN,
      paper: FACTORY,
      origins: ["seed"],
      families: ["semantic"],
      groups: 2,
      inflation: 1.5,
      answer: "path-semantic",
      q: "twin",
      hops: "1",
      open: [TWIN, ANOMALY],
    });
    expect(summary("Nodes")).toBe("Nodes: seed only");
    expect(summary("Edges")).toBe("Edges: semantically near only");
    expect(readout()).toContain("2");
    expect((document.querySelector("[data-topic-search] input") as HTMLInputElement).value).toBe("twin");
    expect((document.querySelector("#topic-hops") as HTMLSelectElement).value).toBe("1");
    expect([...document.querySelectorAll("[data-chip]")].map((chip) => chip.textContent?.trim())).toEqual([TWIN, STANDARDS]);
    expect(document.querySelector("[data-answer-card] h3")?.textContent).toBe("Path over semantic nearness");
    if (view === "/corpus/topics/graph") expect(last().ids()).toContain(`p:${FACTORY}`);
    else expect(document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)?.getAttribute("aria-selected")).toBe("true");
    await settled();
    expect(new URLSearchParams(router.currentRoute.value.fullPath.split("?")[1]).toString()).toBe(new URLSearchParams(EVERY).toString());
  });
});
