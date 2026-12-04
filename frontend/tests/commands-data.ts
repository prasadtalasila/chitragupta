import type { Parameter, ReadView, Spec } from "@/commands/specs";

function parameter(dest: string, extra: Partial<Parameter> = {}): Parameter {
  return { dest, flag: `--${dest}`, kind: "str", many: false, required: false, choices: null, default: null, default_from: null, help: `About ${dest}`, ...extra };
}

export const SPEC: Spec = {
  leaf: "review sample",
  help: "a sample read",
  parameters: [
    parameter("draft", { flag: null, kind: "path", required: true, help: "Path to the draft" }),
    parameter("queries", { flag: "--query", many: true, required: true }),
    parameter("k", { kind: "int", default: 5 }),
    parameter("ratio", { kind: "float", default_from: "config" }),
    parameter("check", { kind: "bool", default: false }),
    parameter("unit", { choices: ["sentence", "paragraph"], default: "sentence" }),
    parameter("tags", { many: true, default: ["a", "b"] }),
    parameter("empty_list", { many: true, default: [] }),
    parameter("write", { kind: "bool", default: false }),
    parameter("plain", { help: null }),
  ],
};

export const VIEW: ReadView = {
  path: "/api/review/sample",
  leaf: "review sample",
  fields: { draft: "draft", query: "queries", k: "k", ratio: "ratio", check: "check", unit: "unit", tags: "tags", plain: "plain" },
  only: { book: "The book's rendered book.tex, which the CLI takes as a path." },
  single: [],
  optional: [],
};

export const GATE_VIEW: ReadView = {
  path: "/api/draft/gate",
  leaf: "draft gate",
  fields: { draft: "paths" },
  only: { book: "The CLI gates the book's rendered book.tex by its path." },
  single: ["draft"],
  optional: ["draft"],
};

export const LIST_VIEW: ReadView = { path: "/api/draft/dossier/list", leaf: "draft dossier list", fields: {}, only: {}, single: [], optional: [] };

export const COVERAGE_VIEW: ReadView = {
  path: "/api/review/coverage",
  leaf: "review coverage",
  fields: { draft: "draft", query: "queries", k: "k" },
  only: {},
  single: [],
  optional: [],
};

export const DOCTOR_VIEW: ReadView = { path: "/api/doctor", leaf: "doctor", fields: {}, only: {}, single: [], optional: [] };

export function dossierList(names: string[] = []) {
  return {
    verb: "draft dossier list",
    command: "chitragupta draft dossier list --json",
    version: "1",
    dossiers_dir: "content/dossiers",
    relpath: "content/dossiers",
    dossiers: names.map((name) => ({
      name,
      draft_missing: false,
      draft: `content/drafts/${name}.md`,
      genre: "survey",
      modified: null,
      folders: [],
      title: null,
    })),
    notes: [],
  };
}
