import { describe, expect, it } from "vitest";

import { labelOf, nodeOf, reportOf, textOf } from "@/commands/report";

describe("labelOf", () => {
  it.each([
    ["retrieval_calls", "Retrieval calls"],
    ["draft-path", "Draft path"],
    ["k", "K"],
    ["__x__", "X"],
  ])("labels %j as %j", (key, label) => {
    expect(labelOf(key)).toBe(label);
  });
});

describe("textOf", () => {
  it("writes scalars, lists of scalars and the rest as text", () => {
    expect(textOf("a")).toBe("a");
    expect(textOf(3)).toBe("3");
    expect(textOf(false)).toBe("false");
    expect(textOf(null)).toBe("—");
    expect(textOf(undefined)).toBe("—");
    expect(textOf(["a", 2, null])).toBe("a, 2, —");
    expect(textOf([{ a: 1 }])).toBe('[{"a":1}]');
    expect(textOf({ a: 1 })).toBe('{"a":1}');
  });
});

describe("nodeOf", () => {
  it("draws a scalar as its text", () => {
    expect(nodeOf(4.5)).toEqual({ kind: "text", text: "4.5" });
  });

  it("draws a list of scalars as a list", () => {
    expect(nodeOf(["a", "b"])).toEqual({ kind: "list", items: [{ kind: "text", text: "a" }, { kind: "text", text: "b" }] });
    expect(nodeOf([])).toEqual({ kind: "list", items: [] });
  });

  it("draws a list of objects with shared keys as a table, columns in first-seen order", () => {
    const node = nodeOf([{ line: 3, kind: "uncited" }, { kind: "single", extra: { a: 1 }, line: 9 }]);
    expect(node).toEqual({
      kind: "table",
      columns: [{ key: "line", label: "Line" }, { key: "kind", label: "Kind" }, { key: "extra", label: "Extra" }],
      rows: [["3", "uncited", "—"], ["9", "single", '{"a":1}']],
    });
  });

  it("draws objects with no shared key, or a mixed list, as a list", () => {
    expect(nodeOf([{ a: 1 }, { b: 2 }])).toMatchObject({ kind: "list", items: [{ kind: "entries" }, { kind: "entries" }] });
    expect(nodeOf([{ a: 1 }, "b"])).toMatchObject({ kind: "list", items: [{ kind: "entries" }, { kind: "text", text: "b" }] });
  });

  it("draws an object as a description list to depth four, then its JSON", () => {
    const deep = { one: { two: { three: { four: { five: 5 } } } } };
    const one = nodeOf(deep);
    expect(one).toMatchObject({ kind: "entries", entries: [{ key: "one", label: "One" }] });
    const two = (one as { entries: { node: unknown }[] }).entries[0]!.node;
    const three = (two as { entries: { node: unknown }[] }).entries[0]!.node;
    const four = (three as { entries: { node: unknown }[] }).entries[0]!.node;
    expect(four).toMatchObject({ kind: "entries", entries: [{ key: "four" }] });
    expect((four as { entries: { node: unknown }[] }).entries[0]!.node).toEqual({ kind: "json", text: JSON.stringify({ five: 5 }, null, 2) });
  });
});

describe("reportOf", () => {
  const payload = { verb: "review sample", version: "1", command: "chitragupta review sample --json", notes: ["a note", 3], draft: "content/drafts/a.md", findings: [] };

  it("hides verb and version, keeps the command and notes apart", () => {
    const report = reportOf(payload);
    expect(report.command).toBe("chitragupta review sample --json");
    expect(report.notes).toEqual(["a note", "3"]);
    expect(report.body).toEqual({
      kind: "entries",
      entries: [
        { key: "draft", label: "Draft", node: { kind: "text", text: "content/drafts/a.md" } },
        { key: "findings", label: "Findings", node: { kind: "list", items: [] } },
      ],
    });
  });

  it("is empty when every list is, and not when one has items or there is none", () => {
    expect(reportOf(payload).empty).toBe(true);
    expect(reportOf({ ...payload, findings: [1] }).empty).toBe(false);
    expect(reportOf({ ok: true }).empty).toBe(false);
  });

  it("has no command or notes when the payload has none", () => {
    expect(reportOf({ ok: true })).toMatchObject({ command: null, notes: [] });
  });
});
