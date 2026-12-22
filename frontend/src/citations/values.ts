import type { Field, Paper } from "@/api/generated/corpus/citations";

export type Value = Paper["values"][string];

// The core's word for sorting by the papers' names.
export const NAME = "name";

export const MARKS: Readonly<Record<Paper["kind"], string>> = { corpus: "rounded-full bg-topic-seed", external: "rounded-[2px] bg-topic-keyword" };

// An attribute may be called `constructor`, so only the paper's own keys count.
export function valueOf(paper: Paper, name: string): Value | undefined {
  return Object.hasOwn(paper.values, name) ? paper.values[name] : undefined;
}

// 20 digits: the default of three would draw a small number as 0.
const NUMBERS = new Intl.NumberFormat("en", { maximumFractionDigits: 20 });

function isYears({ min, max }: Field): boolean {
  return min !== null && max !== null && min >= 1000 && max <= 2100;
}

// One text per item; a list is the core's.
export function textsOf(field: Field, value: Value): string[] {
  if (Array.isArray(value)) return value;
  if (typeof value === "boolean") return [value ? "yes" : "no"];
  if (typeof value === "string") return [value];
  return [isYears(field) ? String(value) : NUMBERS.format(value)];
}

// Only http and https are ever links; the file's text may hold any other scheme.
export function linkOf(text: string): string | null {
  return /^https?:\/\//i.test(text) && URL.canParse(text) ? text : null;
}

export function openAlexLink(text: string): string | null {
  return /^W\d+$/.test(text) ? `https://openalex.org/${text}` : null;
}

export function doiLink(text: string): string | null {
  return /^10\.\d[\d.]*\/./.test(text) ? `https://doi.org/${text.split("/").map(encodeURIComponent).join("/")}` : null;
}
