import { RUN_LABELS, type Run } from "@/workspace/catalogue";

import type { Field, Query, Values } from "./fields";
import { labelOf } from "./labels";
import { READ_VIEWS, type ReadView, WRITE_VIEWS, type WriteView } from "./specs";

export type Fixed = Record<string, string | string[]>;

export type Resolved = { run: Run; write: false; view: ReadView } | { run: Run; write: true; view: WriteView };

export function resolve(run: Run): Resolved {
  const [method, path] = run.split(" ") as ["GET" | "POST", string];
  if (method === "GET") return { run, write: false, view: READ_VIEWS.find((view) => view.path === path)! };
  return { run, write: true, view: WRITE_VIEWS.find((view) => view.path === path)! };
}

export function labelFor(found: Resolved): string {
  return RUN_LABELS[found.run] ?? (found.write ? found.view.label : labelOf(found.view.leaf.split(" ").at(-1)!));
}

// A free-text option the webapp offers as a choice in words, its first choice the default.
const CHOICES: Readonly<Partial<Record<Run, Record<string, Readonly<Record<string, string>>>>>> = {
  "POST /api/draft/retrieve/search/log": { unit: { passage: "Paragraphs", document: "Whole papers" } },
  "POST /api/draft/render": { output_format: { pdf: "PDF", tex: "LaTeX", md: "Markdown", docx: "Word" } },
};

export function shownFields(fields: readonly Field[], fixed: Fixed, run: Run): Field[] {
  const chosen = CHOICES[run] ?? {};
  return fields
    .filter((field) => !(field.name in fixed))
    .map((field) => {
      const words = chosen[field.name];
      return words ? { ...field, choices: Object.keys(words), words, hint: "" } : field;
    });
}

export function startOf(fields: readonly Field[], values: Values): Values {
  return { ...values, ...Object.fromEntries(fields.flatMap((field) => (field.words ? [[field.name, field.choices![0]!]] : []))) };
}

export function needsForm(fields: readonly Field[]): boolean {
  return fields.some((field) => field.required);
}

export function sent(found: Resolved, fixed: Fixed, query: Query): Query {
  const own = Object.fromEntries(Object.entries(fixed).filter(([name]) => name in found.view.fields || name in found.view.only));
  return { ...own, ...query };
}

const TEXT = [".md", ".tex", ".txt", ".json", ".csv", ".bib"];

export function isText(path: string): boolean {
  return TEXT.some((suffix) => path.toLowerCase().endsWith(suffix));
}
