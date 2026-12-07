import type { Field, Query } from "@/commands/fields";
import { labelOf } from "@/commands/report";
import { READ_VIEWS, type ReadView, WRITE_VIEWS, type WriteView } from "@/commands/specs";
import { RUN_LABELS, type Run } from "@/workspace/catalogue";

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

export function shownFields(fields: readonly Field[], fixed: Fixed): Field[] {
  return fields.filter((field) => !(field.name in fixed));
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
