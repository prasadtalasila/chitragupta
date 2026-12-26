import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as topicsApi from "@/api/topics";

import { unmountAll } from "./helpers";
import { openGroups, prepare, readout, slide, topicsAt } from "./topics-dom";
import { GRAPH, topicsServer } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

function listed(): string[] {
  return [...document.querySelectorAll("[data-hierarchy] li")].map((row) => row.textContent!.replace(/\s+/g, " ").trim());
}

const closestLast = () => topicsServer(() => Promise.resolve({ ...GRAPH, hierarchy: [GRAPH.hierarchy[1]!, GRAPH.hierarchy[0]!, ...GRAPH.hierarchy.slice(2)] }));

describe("the Groups control", () => {
  it("says the cut on the button, and when the tree gives fewer", async () => {
    await topicsAt();
    expect(readout()).toBe("Groups: 8 (the tree gives 5)");
    await slide(2);
    expect(readout()).toBe("Groups: 2");
  });

  it("asks for a new cut only when the slider is released", async () => {
    const { fetched } = await topicsAt();
    await slide(2, false);
    expect(readout()).toContain("Groups: 2");
    expect(fetched.asks).toHaveLength(1);
    await slide(2);
    expect(fetched.asks.at(-1)).toEqual({ groups: "2", origins: undefined });
  });

  it("lists the merges closest first, with their distances to two places and a group named by a topic under it", async () => {
    await topicsAt("/corpus/topics/table", 1440, closestLast);
    await openGroups();
    expect(listed().filter((row) => !row.startsWith("Cut"))).toEqual([
      "topic-0 + anomaly detection at 0.24",
      "topic-1 + interoperability standards at 0.41",
      "digital twin + the group of topic-1 at 0.95",
      "the group of topic-0 + the group of digital twin at 1.55",
    ]);
  });

  it("keeps a topic whose label looks like an id as that topic", async () => {
    const renamed = JSON.parse(JSON.stringify(GRAPH).replaceAll('"topic-1"', '"node-1"'));
    await topicsAt("/corpus/topics/table", 1440, () => topicsServer(() => Promise.resolve(renamed)));
    await openGroups();
    expect(listed().filter((row) => !row.startsWith("Cut"))).toContain("digital twin + node-1 at 0.95");
  });

  it("marks where the cut falls, before, between and after the merges", async () => {
    await topicsAt();
    await openGroups();
    expect(listed()[0]).toBe("Cut here: 5 groups");
    expect(document.querySelector("[data-cut]")).not.toBeNull();
    await slide(2);
    expect(listed().indexOf("Cut here: 2 groups")).toBe(3);
    await slide(3);
    expect(listed().indexOf("Cut here: 3 groups")).toBe(2);
    await slide(1);
    expect(listed().at(-1)).toBe("Cut here: 1 group");
  });

  it("draws no marker while the cut is loading", async () => {
    await topicsAt();
    await openGroups();
    expect(document.querySelector("[data-cut]")).not.toBeNull();
    vi.spyOn(topicsApi, "discover").mockImplementation(() => new Promise(() => {}));
    await slide(3);
    expect(document.querySelector("[data-cut]")).toBeNull();
    expect(listed()).toHaveLength(4);
  });

  it("leaves out a merge that names a topic the Nodes choice hid", async () => {
    await topicsAt("/corpus/topics/table?origins=seed");
    await openGroups();
    expect(listed().filter((row) => !row.startsWith("Cut"))).toEqual(["digital twin + interoperability standards at 0.95", "anomaly detection + the group of digital twin at 1.55"]);
  });

  it("says so when no merge is stored", async () => {
    await topicsAt("/corpus/topics/table", 1440, () => topicsServer(() => Promise.resolve({ ...GRAPH, hierarchy: [] })));
    await openGroups();
    expect(document.querySelector("[data-hierarchy]")).toBeNull();
    expect(document.querySelector("[data-no-merges]")?.textContent).toContain("No merge is stored");
  });

  it("makes the slider a 44px target on a narrow window and the list scroll inside the popover", async () => {
    await topicsAt("/corpus/topics/table", 390);
    await openGroups();
    expect(document.querySelector("#topic-groups")?.classList.contains("h-11")).toBe(true);
    const list = document.querySelector("[data-hierarchy]")!;
    expect(list.classList.contains("overflow-y-auto")).toBe(true);
    expect(list.getAttribute("tabindex")).toBe("0");
  });

  it("names the first shown topic under a side, drops a row with nothing shown on a side, and writes a lone shown leaf as that topic", async () => {
    const merge = (id: string, a: string, b: string, distance: number) => ({ id, a, b, distance });
    const kept = GRAPH.topics.filter((topic) => ["topic-0", "digital twin", "anomaly detection"].includes(topic.label));
    const hierarchy = [
      merge("node-1", "topic-1", "digital twin", 0.3),
      merge("node-2", "node-1", "topic-0", 0.5),
      merge("node-3", "interoperability standards", "topic-1", 0.6),
      merge("node-4", "node-3", "anomaly detection", 0.7),
      merge("node-5", "node-2", "anomaly detection", 0.9),
      merge("node-6", "anomaly detection", "topic-1", 0.8),
    ];
    await topicsAt("/corpus/topics/table", 1440, () => topicsServer(() => Promise.resolve({ ...GRAPH, topics: kept, hierarchy })));
    await openGroups();
    expect(listed().filter((row) => !row.startsWith("Cut"))).toEqual(["digital twin + topic-0 at 0.50", "the group of digital twin + anomaly detection at 0.90"]);
  });
});
