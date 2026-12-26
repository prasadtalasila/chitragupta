import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as topicsApi from "@/api/topics";
import TopicDetails from "@/topics/TopicDetails.vue";

import { unmountAll } from "./helpers";
import { button, chosen, click, popup, prepare, rows, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, DATA, EMERGENT, FACTORY, last, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

function picker(name: string): HTMLElement {
  return document.querySelector(`[data-picker="${name}"]`) as HTMLElement;
}

async function open(name: string) {
  await click(picker(name));
}

async function untick(value: string, on = false) {
  const box = document.querySelector(`[data-choice="${value}"]`) as HTMLInputElement;
  box.checked = on;
  box.dispatchEvent(new Event("change", { bubbles: true }));
  await settled();
  return box;
}

function note(): string {
  return document.querySelector("[role='dialog'] [role='status']")?.textContent ?? "";
}

describe("the Nodes picker", () => {
  it("says its state while shut, and the whole view follows a class going out", async () => {
    const { topics, fetched } = await topicsAt(`/corpus/topics/table?pin=topic-0&sel=topic-0`);
    expect(picker("Nodes").textContent).toBe("Nodes: all 4 origins");
    await open("Nodes");
    for (const origin of ["seed", "keyword", "corroborated"]) await untick(origin);
    expect(picker("Nodes").textContent).toBe("Nodes: emergent only");
    expect(fetched.loaded).toHaveBeenLastCalledWith("emergent");
    expect(rows()).toEqual(["topic-0", "topic-1"]);
    await untick("seed", true);
    expect(picker("Nodes").textContent).toBe("Nodes: seed, emergent only");
    await untick("keyword", true);
    await untick("corroborated", true);
    await untick("emergent");
    expect(picker("Nodes").textContent).toBe("Nodes: all but emergent");
    expect([topics.settings.pins, topics.settings.sel]).toEqual([[], null]);
  });

  it("refuses to untick the last class, saying why, and forgets the refusal when reopened", async () => {
    await topicsAt("/corpus/topics/table?origins=emergent", 1440, () => topicsServer((origins) => Promise.resolve(origins ? EMERGENT : EMERGENT)));
    await open("Nodes");
    const box = await untick("emergent");
    expect(box.checked).toBe(true);
    expect(note()).toContain("an empty canvas would read as an empty corpus");
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settled();
    await open("Nodes");
    expect(note()).toBe("");
  });
});

describe("the Edges picker", () => {
  it("takes a family out of the canvas, the hop walk and the path buttons, and refuses the last", async () => {
    const { fetched, topics } = await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(STANDARDS)}&ask=path-overlap`);
    expect(picker("Edges").textContent).toBe("Edges: both");
    await open("Edges");
    await untick("overlap");
    expect(picker("Edges").textContent).toBe("Edges: semantically near only");
    expect(fetched.asks.at(-1)).toEqual({ phrase: STANDARDS, hops: "2", family: "semantic", origins: undefined });
    expect(topics.settings.answer).toBeNull();
    expect(document.querySelector("[data-answer-card]")).toBeNull();
    expect(last().ids().every((id) => !id.startsWith("e:overlap"))).toBe(true);
    const box = await untick("semantic");
    expect([box.checked, note()]).toEqual([true, "One stays on: an empty canvas would read as an empty corpus."]);
    await switchTo("path");
    expect([...document.querySelectorAll("[data-pair-row] [data-ask]")].map((found) => found.getAttribute("data-ask"))).toEqual(["path-semantic", "why"]);
  });
});

describe("papers as nodes", () => {
  it("opens a topic's papers from Details, says the cap, and closes them again", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?groups=5&sel=${encodeURIComponent(TWIN)}&open=topic-0&open=topic-1`);
    const toggle = () => document.querySelector("[data-open-papers]") as HTMLElement;
    expect(toggle().textContent).toBe("Open papers as nodes");
    await click(toggle());
    expect(topics.settings.open).toEqual(["topic-0", "topic-1", TWIN]);
    expect(toggle().textContent).toBe("Close papers on the graph");
    expect(last().ids()).toContain(`p:${FACTORY}`);
    topics.select(ANOMALY);
    await settled();
    await click(toggle());
    expect(document.querySelector("[data-topic-toolbar] [role='status']")?.textContent).toContain("three topics at a time");
    topics.select(TWIN);
    await settled();
    await click(toggle());
    expect(topics.settings.open).toEqual(["topic-0", "topic-1"]);
    expect(document.querySelector("[data-topic-toolbar] [role='status']")).toBeNull();
  });

  it("shows a paper node's entry, its topics and the bridge the compare route names", async () => {
    const { fetched, topics } = await topicsAt(`/corpus/topics/graph?groups=5&open=${encodeURIComponent(TWIN)}&open=${encodeURIComponent(ANOMALY)}`);
    expect(fetched.asks).toEqual(expect.arrayContaining([{ compare: [TWIN, ANOMALY], origins: undefined }]));
    expect(last().classesOf(`p:${FACTORY}`)).toBe("paper bridge");
    last().emit("tap", last().node(`p:${FACTORY}`));
    await settled();
    const card = document.querySelector("[data-paper-card]") as HTMLElement;
    expect(chosen()).toBe(FACTORY);
    expect(card.querySelector("a")?.getAttribute("href")).toBe(`#/paper/${FACTORY}`);
    expect(card.querySelector("[data-bridge]")?.textContent).toBe(`This paper bridges ${TWIN} and ${ANOMALY}: it is a member of each.`);
    await click(button(TWIN, card));
    expect([topics.settings.sel, topics.settings.paper]).toEqual([TWIN, null]);
  });

  it("names no bridge with one topic open, and says while it reads a paper and why it could not", async () => {
    topicsServer();
    let fail: (error: Error) => void = () => {};
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) => (ask.paper ? new Promise((_, reject) => (fail = reject)) : Promise.resolve(answerFor(ask))));
    const { topics } = await topicsAt(`/corpus/topics/graph?groups=5&open=${encodeURIComponent(TWIN)}&paper=${FACTORY}`, 1440, () => ({ asks: [] }) as never);
    const details = () => popup()?.textContent;
    expect(details()).toContain(`Reading ${FACTORY}`);
    fail(new Refusal("404", "", { reason: "not_found", message: `${FACTORY} is in no topic`, exit_code: 1 }));
    await settled();
    expect(details()).toContain("is in no topic");
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) => (ask.paper ? Promise.reject(new Refusal("no answer")) : Promise.resolve(answerFor(ask))));
    topics.selectPaper("sample_dt_sync_2023");
    await settled();
    expect(details()).toContain("The server is not answering.");
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) => Promise.resolve(answerFor(ask)));
    topics.selectPaper(FACTORY);
    await settled();
    expect(document.querySelector("[data-paper-card] [data-bridge]")).toBeNull();
    expect(DATA.paper).toMatchObject({ citekey: FACTORY });
  });
});

describe("the merge hierarchy in the details with nothing chosen", () => {
  it("lists the stored merges, leaving out a row that names a topic the Nodes choice hid", async () => {
    const merges = async (at: string, server = topicsServer) => {
      const { pinia } = await topicsAt(at, 1440, server);
      const details = mount(TopicDetails, { global: { plugins: [pinia] } });
      return details.findAll("[data-hierarchy] li").map((row) => row.text());
    };
    expect(await merges("/corpus/topics/table")).toEqual([
      "node-0: topic-0 + anomaly detection at 0.24",
      "node-1: topic-1 + interoperability standards at 0.41",
      "node-2: digital twin + node-1 at 0.95",
      "node-3: node-0 + node-2 at 1.55",
    ]);
    unmountAll();
    expect(await merges("/corpus/topics/table?origins=seed")).toEqual(["node-2: digital twin + node-1 at 0.95", "node-3: node-0 + node-2 at 1.55"]);
    unmountAll();
    expect(await merges("/corpus/topics/table", () => topicsServer(() => Promise.resolve({ ...EMERGENT, hierarchy: [] })))).toEqual([]);
  });
});
