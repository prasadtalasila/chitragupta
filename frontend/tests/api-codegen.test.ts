// @vitest-environment node
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { generate } from "../scripts/api-codegen";

const PING = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  $id: "urn:chitragupta:schema:x/ping",
  title: "PingPayload",
  type: "object",
  properties: { verb: { const: "x ping" }, count: { type: "integer" } },
  required: ["verb", "count"],
  additionalProperties: false,
};

const ROOT = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  $id: "urn:chitragupta:schema:root",
  title: "RootPayload",
  type: "object",
  properties: { entry: { $ref: "#/$defs/Entry" } },
  required: ["entry"],
  additionalProperties: false,
  $defs: {
    Entry: {
      title: "Entry",
      type: "object",
      properties: { name: { type: "string" } },
      required: ["name"],
      additionalProperties: false,
    },
  },
};

const SPEC = { leaf: "x ping", help: "ping it", parameters: [] };

let work: string;
let schemas: string;
let out: string;

function put(file: string, text: string): void {
  mkdirSync(path.dirname(file), { recursive: true });
  writeFileSync(file, text, "utf8");
}

beforeEach(() => {
  work = mkdtempSync(path.join(tmpdir(), "gen-api-"));
  schemas = path.join(work, "schemas");
  out = path.join(work, "generated");
  put(path.join(schemas, "x", "ping.schema.json"), JSON.stringify(PING));
  put(path.join(schemas, "root.schema.json"), JSON.stringify(ROOT));
  put(path.join(schemas, "README.md"), "not a schema");
  put(path.join(schemas, "x", "ping.params.json"), `${JSON.stringify(SPEC, null, 2)}\n`);
  put(path.join(schemas, "webapp", "read-views.json"), "[]\n");
  put(path.join(schemas, "webapp", "write-views.json"), '[{"path":"/api/x"}]\n');
  put(path.join(schemas, "webapp", "upload-limit.json"), '{"bytes":5}\n');
});

afterEach(() => {
  rmSync(work, { recursive: true, force: true });
});

describe("generate", () => {
  it("writes types, a validator and its declaration for each schema, mirroring the path", async () => {
    expect(await generate(schemas, out)).toBe(2);
    const types = readFileSync(path.join(out, "x", "ping.ts"), "utf8");
    expect(types).toContain("export interface PingPayload");
    expect(types).toContain('verb: "x ping";');
    expect(readFileSync(path.join(out, "root.ts"), "utf8")).toContain("export interface Entry");
    const declaration = readFileSync(path.join(out, "x", "ping.validate.d.ts"), "utf8");
    expect(declaration).toContain('import type { PingPayload } from "./ping";');
    expect(declaration).toContain("(doc: unknown) => doc is PingPayload");
    expect(existsSync(path.join(out, "README.ts"))).toBe(false);
  });

  it("copies each parameter spec under params/, mirroring the path, and compiles none", async () => {
    await generate(schemas, out);
    const copied = path.join(out, "params", "x", "ping.json");
    expect(readFileSync(copied, "utf8")).toBe(readFileSync(path.join(schemas, "x", "ping.params.json"), "utf8"));
    expect(existsSync(path.join(out, "x", "ping.params.ts"))).toBe(false);
  });

  it("copies the read-views and write-views tables under params/", async () => {
    await generate(schemas, out);
    expect(readFileSync(path.join(out, "params", "read-views.json"), "utf8")).toBe("[]\n");
    expect(readFileSync(path.join(out, "params", "write-views.json"), "utf8")).toBe('[{"path":"/api/x"}]\n');
  });

  it("copies the upload's limit beside the types, since it names no command", async () => {
    await generate(schemas, out);
    expect(readFileSync(path.join(out, "webapp", "upload-limit.json"), "utf8")).toBe('{"bytes":5}\n');
  });

  it("writes a standalone validator that imports nothing and checks the schema", async () => {
    await generate(schemas, out);
    const file = path.join(out, "root.validate.js");
    expect(readFileSync(file, "utf8")).not.toMatch(/\bimport\b|\brequire\(/);
    const { default: validate } = await import(pathToFileURL(file).href);
    expect(validate({ entry: { name: "a" } })).toBe(true);
    expect(validate({ entry: { name: 1 } })).toBe(false);
    expect(validate.errors[0].instancePath).toBe("/entry/name");
  });

  it("removes what an earlier run wrote for a schema that is gone", async () => {
    put(path.join(out, "gone", "old.ts"), "export {};");
    await generate(schemas, out);
    expect(existsSync(path.join(out, "gone"))).toBe(false);
  });

  it("writes the same bytes on a second run", async () => {
    await generate(schemas, out);
    const first = readFileSync(path.join(out, "x", "ping.validate.js"), "utf8");
    await generate(schemas, out);
    expect(readFileSync(path.join(out, "x", "ping.validate.js"), "utf8")).toBe(first);
  });
});
