import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { READ_VIEWS, specFor } from "@/commands/specs";

const COMMANDS = path.resolve(__dirname, "../src/commands");
const PARAMS = path.resolve(__dirname, "../src/api/generated/params");

function filesUnder(dir: string): string[] {
  return readdirSync(dir, { recursive: true, encoding: "utf8" }).filter((name) => name.includes("."));
}

function squash(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9]/g, "");
}

const LEAVES = filesUnder(PARAMS)
  .filter((name) => !["read-views.json", "write-views.json"].includes(name))
  .map((name) => (JSON.parse(readFileSync(path.join(PARAMS, name), "utf8")) as { leaf: string }).leaf);

describe("the specs", () => {
  it("loads a leaf's generated spec", async () => {
    const spec = await specFor("review coverage");
    expect(spec.leaf).toBe("review coverage");
    expect(spec.parameters.map((found) => found.dest)).toContain("queries");
    expect((await specFor("doctor")).leaf).toBe("doctor");
  });

  it("refuses a leaf with no spec", async () => {
    await expect(specFor("review nothing")).rejects.toThrow("No parameter spec for review nothing.");
  });

  it("loads every leaf's spec", async () => {
    const loaded = await Promise.all(LEAVES.map((leaf) => specFor(leaf)));
    expect(loaded.map((spec) => spec.leaf)).toEqual(LEAVES);
  });

  it("names no issue in any read view's spec, since the page shows none", async () => {
    const specs = await Promise.all(READ_VIEWS.map((view) => specFor(view.leaf)));
    expect(specs.filter((spec) => /#\d/.test(JSON.stringify(spec))).map((spec) => spec.leaf)).toEqual([]);
  });

  it("names a generated spec for every read view", () => {
    expect(READ_VIEWS).toHaveLength(42);
    for (const view of READ_VIEWS) expect(LEAVES).toContain(view.leaf);
  });

  it("names no file under commands/ after a verb", () => {
    const verbs = new Set(LEAVES.flatMap((leaf) => [squash(leaf), squash(leaf.split(" ").at(-1)!)]));
    expect(verbs.has("coverage")).toBe(true);
    const named = filesUnder(COMMANDS).filter((name) => verbs.has(squash(path.basename(name).split(".")[0]!)));
    expect(named).toEqual([]);
  });
});
