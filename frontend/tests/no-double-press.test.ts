import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "../src");
const DOCS = join(__dirname, "../../docs/web");
const WORDS = /double[\s-]?(?:click|tap|press)/i;

function linesOf(folder: string, files: RegExp, banned: RegExp): string[] {
  return readdirSync(folder, { recursive: true, encoding: "utf8" })
    .filter((file) => files.test(file))
    .flatMap((file) =>
      readFileSync(join(folder, file), "utf8")
        .split("\n")
        .flatMap((line, index) => (banned.test(line) ? [`${file}:${index + 1}: ${line.trim()}`] : [])),
    );
}

describe("nothing needs a double press", () => {
  it.each([/dbl(?:click|tap)/i, WORDS])("no source file has %s", (banned) => {
    expect(linesOf(SRC, /\.(?:vue|ts|css|js)$/, banned)).toEqual([]);
  });

  it("no page of the webapp's documentation tells of one", () => {
    expect(linesOf(DOCS, /\.md$/, WORDS)).toEqual([]);
  });
});
