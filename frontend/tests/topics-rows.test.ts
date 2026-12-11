import { describe, expect, it } from "vitest";

import type { GraphTopic } from "@/api/generated/api/topic-graph";
import { groupRows, linksOf, matches, roleOf, sorted } from "@/topics/rows";

import { GRAPH, TWIN, USE } from "./topics-fixture";

const twin = GRAPH.topics.find((topic) => topic.label === TWIN)!;
const ROWS = groupRows(GRAPH, [{ label: "all", members: GRAPH.topics.map((topic) => topic.label) }], ["overlap", "semantic"], "", { column: "topic", desc: false })[0]!.rows;

describe("the topic table's rows", () => {
  it("read the core's role per family the Edges choice keeps", () => {
    expect(roleOf(twin, ["overlap", "semantic"])).toBe("— · theme");
    expect(roleOf(twin, ["semantic"])).toBe("theme");
    expect(roleOf({ ...twin, roles: { overlap: "single", semantic: "single" } }, ["overlap", "semantic"])).toBe("one link");
    expect(roleOf({ ...twin, roles: { overlap: "bridge", semantic: "theme" } }, ["overlap"])).toBe("bridge");
    expect(roleOf({ ...twin, roles: undefined } as GraphTopic, ["overlap"])).toBe("—");
  });

  it("count the links the drawn families carry", () => {
    expect(linksOf(twin, ["overlap", "semantic"])).toBe(4);
    expect(linksOf(twin, ["overlap"])).toBe(0);
  });

  it("match a label or a term, ignoring case and spaces", () => {
    expect(matches(twin, "  ")).toBe(true);
    expect(matches(twin, "TWIN")).toBe(true);
    expect(matches(GRAPH.topics[0]!, "SYNTHETIC")).toBe(true);
    expect(matches(twin, "zzz")).toBe(false);
  });

  it.each([
    ["topic", ["anomaly detection", "digital twin", "interoperability standards", "topic-0", "topic-1"]],
    ["papers", ["anomaly detection", "topic-1", "topic-0", "interoperability standards", "digital twin"]],
    ["origin", ["anomaly detection", "digital twin", "interoperability standards", "topic-0", "topic-1"]],
    ["role", ["anomaly detection", "digital twin", "interoperability standards", "topic-0", "topic-1"]],
    ["links", ["anomaly detection", "digital twin", "interoperability standards", "topic-0", "topic-1"]],
  ] as const)("sort by %s, and reverse it", (column, order) => {
    expect(sorted(ROWS, { column, desc: false }).map((row) => row.label)).toEqual(order);
    expect(sorted(ROWS, { column, desc: true }).map((row) => row.label)).toEqual([...order].reverse());
  });

  it("group under the cut in its order, leaving out a group the filter empties and a label the graph lacks", () => {
    const groups = groupRows(GRAPH, [{ label: "a", members: ["topic-0", "gone"] }, { label: "b", members: [TWIN] }], ["semantic"], "digital twin", { column: "topic", desc: false });
    expect(groups.map((group) => [group.label, group.rows.map((row) => row.label)])).toEqual([["a", ["topic-0"]], ["b", [TWIN]]]);
    expect(groups[1]!.rows[0]).toEqual({ label: TWIN, papers: 5, origin: "seed", role: "theme", links: 4 });
    expect(groupRows(GRAPH, [{ label: "a", members: ["topic-0", "gone"] }], ["semantic"], "standards", { column: "topic", desc: false })).toEqual([]);
  });
});

describe("the Drafts column", () => {
  const withUse = groupRows(GRAPH, [{ label: "all", members: GRAPH.topics.map((topic) => topic.label) }], ["overlap", "semantic"], "", { column: "topic", desc: false }, USE)[0]!.rows;

  it("joins each topic to its summary by label, leaving a topic the summary lacks without one", () => {
    expect(withUse.find((row) => row.label === TWIN)!.drafts).toEqual({ topic: TWIN, members: 5, used: 3, rejected: 1, unused: 1 });
    expect(withUse.find((row) => row.label === "topic-1")!.drafts).toBeUndefined();
    expect(ROWS.every((row) => row.drafts === undefined)).toBe(true);
  });

  it("sort by used, with a topic lacking a summary last in either direction", () => {
    expect(sorted(withUse, { column: "drafts", desc: false }).map((row) => row.label)).toEqual(["anomaly detection", "topic-0", "interoperability standards", TWIN, "topic-1"]);
    expect(sorted(withUse, { column: "drafts", desc: true }).map((row) => row.label)).toEqual([TWIN, "interoperability standards", "topic-0", "anomaly detection", "topic-1"]);
  });

  it("keep every row in label order when none has a summary", () => {
    expect(sorted(ROWS, { column: "drafts", desc: true }).map((row) => row.label)).toEqual(["anomaly detection", "digital twin", "interoperability standards", "topic-0", "topic-1"]);
  });
});
