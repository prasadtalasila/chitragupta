// @vitest-environment node
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { CURSOR_MODULE, rekaCursor } from "../build/reka-cursor";

const REGISTRY = path.join("/x", "node_modules", "reka-ui", "dist", "utils", "registry.js");

type Hooks = {
  resolveId(source: string, importer?: string): string | null;
  buildEnd(this: { error(message: string): never }, error?: Error): void;
};

function plugin(): Hooks {
  return rekaCursor() as unknown as Hooks;
}

const context = {
  error(message: string): never {
    throw new Error(message);
  },
};

describe("rekaCursor", () => {
  it("points the splitter registry's cursor import at the app's own module", () => {
    expect(plugin().resolveId("./style.js", REGISTRY)).toBe(CURSOR_MODULE);
    expect(plugin().resolveId("./style.js", REGISTRY.replaceAll(path.sep, "\\"))).toBe(CURSOR_MODULE);
    expect(CURSOR_MODULE).toMatch(/src[\\\\/]lib[\\\\/]splitterCursor\.ts$/);
  });

  it("leaves every other import alone", () => {
    const hooks = plugin();
    expect(hooks.resolveId("./style.js", REGISTRY.replace("registry", "other"))).toBeNull();
    expect(hooks.resolveId("./other.js", REGISTRY)).toBeNull();
    expect(hooks.resolveId("./style.js", undefined)).toBeNull();
  });

  it("fails the build when Reka no longer imports its cursor from there", () => {
    const error = vi.spyOn(context, "error");
    expect(() => plugin().buildEnd.call(context)).toThrow("splitter");
    const hooks = plugin();
    hooks.resolveId("./style.js", REGISTRY);
    hooks.buildEnd.call(context);
    expect(error).toHaveBeenCalledTimes(1);
  });

  it("stays quiet when the build failed for another reason", () => {
    expect(() => plugin().buildEnd.call(context, new Error("other"))).not.toThrow();
  });
});
