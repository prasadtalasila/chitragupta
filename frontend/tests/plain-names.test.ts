import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import ts from "typescript";
import { describe, expect, it } from "vitest";

import { corpusView } from "@/corpus/views";
import { gateFindings } from "@/editor/findings";
import { NOT_IN_LEDGER } from "@/outline/folds";
import { TASK_MARKS } from "@/steps/marks";
import { TOOL_NAMES } from "@/workspace/toolNames";

const SRC = join(process.cwd(), "src");

function shownOldWords(): string[] {
  const files = readdirSync(SRC, { recursive: true, encoding: "utf8" }).filter((file) => file.endsWith(".vue"));
  return files.flatMap((file) => {
    const template = readFileSync(join(SRC, file), "utf8").split(/^<template>/m)[1] ?? "";
    const shown = template
      .replace(/<!--[\s\S]*?-->/g, "")
      .replace(/\{\{[\s\S]*?\}\}/g, "")
      .replace(/\s(?::|@|#|v-|data-|class=|id=|aria-labelledby=|name=)[^\s=>]*(?:="[^"]*")?/g, " ")
      .replace(/<\/?[A-Za-z][\w-]*/g, "");
    return shown.split("\n").filter((line) => OLD.test(line)).map((line) => `${file}: ${line.trim()}`);
  });
}

const OLD = /\b(gates?|gated|ledger|library)\b/i;
// Commands, a selector, a reason's code, a statistical test, and the report a failed check gives the agent.
const KEPT = ["draft gate", "corpus ledger", "/api/corpus/ledger", ".cm-not-in-ledger", "no ledger", "hypergeometric gate", "The citation gate failed on "];

export function oldWords(source: string): string[] {
  const found: string[] = [];
  const visit = (node: ts.Node): void => {
    if (ts.isStringLiteralLike(node) || ts.isTemplateHead(node) || ts.isTemplateMiddleOrTemplateTail(node)) {
      const said = KEPT.reduce((text, kept) => text.replaceAll(kept, ""), node.text);
      if (/\S\s\S/.test(node.text) && OLD.test(said)) found.push(node.text);
    }
    ts.forEachChild(node, visit);
  };
  visit(ts.createSourceFile("a.ts", source, ts.ScriptTarget.Latest, true));
  return found;
}

function scriptsOf(file: string): string {
  const text = readFileSync(join(SRC, file), "utf8");
  if (file.endsWith(".ts")) return text;
  const [script, template] = [/<script[^>]*>([\s\S]*?)<\/script>/.exec(text)?.[1] ?? "", text.split(/^<template>/m)[1] ?? ""];
  // An attribute's quoted text, such as a toast's in a click handler.
  const quoted = [...template.replace(/<!--[\s\S]*?-->/g, "").matchAll(/'([^'\n]*)'/g)].map((one) => JSON.stringify(one[1]));
  return [script, ...quoted].join(";\n");
}

describe("the webapp's plain names", () => {
  it("names the corpus views and step marks plainly", () => {
    expect(corpusView("ledger").label).toBe("All papers");
    expect(corpusView("ledger").path).toBe("/corpus/ledger");
    expect(TASK_MARKS.unrecorded.words).toBe("not tracked");
    expect(NOT_IN_LEDGER).toBe("Not a parsed paper in your corpus");
    expect(TOOL_NAMES.gate).toEqual({ label: "Check citations", command: "chitragupta draft gate" });
  });

  it("shows no webapp text that says gate, ledger or library", () => {
    expect(shownOldWords()).toEqual([]);
  });

  it("finds an old word in a sentence of a script, and leaves a name alone", () => {
    expect(oldWords('const a = "gate"; const b = `the ${a} gates it`; const c = "chitragupta draft gate";')).toEqual([" gates it"]);
  });

  it("says no old word from a script", () => {
    const files = readdirSync(SRC, { recursive: true, encoding: "utf8" }).filter((file) => /\.(?:ts|vue)$/.test(file) && !file.includes("generated"));
    expect(files.flatMap((file) => oldWords(scriptsOf(file)).map((said) => `${file}: ${said}`))).toEqual([]);
  });

  it("names a finding of the citation check by what it checks", () => {
    const [found] = gateFindings({ gate: { files: [{ path: "a.md", ok: false, citekeys: 1, outside: null, unknown: [{ line: 2, citekey: "x", status: null }] }] } } as never);
    expect(found!.source).toBe("citations");
  });
});
