import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { corpusView } from "@/corpus/views";
import { NOT_IN_LEDGER } from "@/outline/folds";
import { TASK_MARKS } from "@/steps/marks";
import { TOOL_NAMES } from "@/workspace/toolNames";

const SRC = join(process.cwd(), "src");

function shownLedgerWords(): string[] {
  const files = readdirSync(SRC, { recursive: true, encoding: "utf8" }).filter((file) => file.endsWith(".vue"));
  return files.flatMap((file) => {
    const template = readFileSync(join(SRC, file), "utf8").split(/^<template>/m)[1] ?? "";
    const shown = template
      .replace(/<!--[\s\S]*?-->/g, "")
      .replace(/\{\{[\s\S]*?\}\}/g, "")
      .replace(/\s(?::|@|#|v-|data-|class=|id=|aria-labelledby=|name=)[^\s=>]*(?:="[^"]*")?/g, " ")
      .replace(/<\/?[A-Za-z][\w-]*/g, "");
    return shown.split("\n").filter((line) => /\bledger\b/i.test(line)).map((line) => `${file}: ${line.trim()}`);
  });
}

describe("the webapp's plain names", () => {
  it("names the corpus views and step marks plainly", () => {
    expect(corpusView("ledger").label).toBe("All papers");
    expect(corpusView("ledger").path).toBe("/corpus/ledger");
    expect(TASK_MARKS.unrecorded.words).toBe("not tracked");
    expect(NOT_IN_LEDGER).toBe("Not a parsed paper in your corpus");
    expect(TOOL_NAMES.gate).toEqual({ label: "Check citations", command: "chitragupta draft gate" });
  });

  it("shows no webapp text that says ledger", () => {
    expect(shownLedgerWords()).toEqual([]);
  });
});
