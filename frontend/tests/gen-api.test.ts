// @vitest-environment node
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { generate } from "../scripts/api-codegen";

vi.mock("../scripts/api-codegen", () => ({ generate: vi.fn() }));

describe("gen-api.mjs", () => {
  it("generates from the committed schemas into src/api/generated", async () => {
    await import(new URL("../scripts/gen-api.mjs", import.meta.url).href);
    const [schemas, out] = vi.mocked(generate).mock.calls[0] ?? [];
    const frontend = path.resolve(import.meta.dirname, "..");
    expect(path.resolve(String(schemas))).toBe(path.join(frontend, "..", "assets", "schemas"));
    expect(path.resolve(String(out))).toBe(path.join(frontend, "src", "api", "generated"));
  });
});
