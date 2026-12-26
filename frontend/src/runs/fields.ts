import { labelOf } from "./labels";
import type { Kind, Parameter, ReadView, Spec } from "./specs";

export interface Field {
  name: string;
  label: string;
  kind: Kind;
  many: boolean;
  required: boolean;
  choices: string[] | null;
  help: string;
  hint: string;
  // Each choice in words; a field that has them always holds one of its choices.
  words?: Readonly<Record<string, string>>;
}

export type Value = string | boolean | string[];
export type Values = Record<string, Value>;
export type Query = Record<string, string | string[]>;

const INT = /^-?\d+$/;
const FLOAT = /^-?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/;

function hintOf(parameter: Parameter): string {
  if (parameter.default_from === "config") return "Default: from config.toml";
  const given = parameter.default;
  if (given === null || typeof given === "boolean" || (Array.isArray(given) && !given.length)) return "";
  return `Default: ${Array.isArray(given) ? given.join(", ") : String(given)}`;
}

// Options too short to read as words; the rest are their flag's words.
const WORDS: Readonly<Record<string, string>> = {
  k: "Number of results",
  n: "Run length",
  q: "Query",
  in: "Search in",
  by: "Approved by",
  at: "Up to snapshot",
  idx: "Index file",
  csl: "Citation style",
  out: "Write an overview",
  chars: "Characters in each extract",
  "y-prev": "The section's own text",
  unrecorded: "Only the change that is not recorded yet",
};

// For a flag whose own help is written for this repository, not for a reader.
const HELPS: Readonly<Record<string, string>> = {
  "y-prev": "What you wrote in this section. A second round searches with it added to the query.",
};

function wordsOf(name: string): string {
  return WORDS[name] ?? labelOf(name);
}

// A form names options in words: a flag the CLI's help mentions becomes the words its field shows.
function helpOf(help: string): string {
  return help.replace(/(?<![\w-])--([a-z][a-z0-9-]*)/g, (_, flag: string) => `"${wordsOf(flag)}"`);
}

function fromSpec(name: string, parameter: Parameter, single: boolean, optional: boolean): Field {
  const flag = parameter.flag ? parameter.flag.replace(/^-+/, "") : name;
  const label = wordsOf(flag);
  const help = HELPS[flag] ?? helpOf(parameter.help ?? "");
  return {
    name,
    label,
    kind: parameter.kind,
    many: parameter.many && !single,
    required: parameter.required && !optional,
    choices: parameter.choices && parameter.choices.map(String),
    help: help === label ? "" : help,
    hint: hintOf(parameter),
  };
}

function routeOnly(name: string, reason: string): Field {
  return { name, label: labelOf(name), kind: "path", many: false, required: false, choices: null, help: "", hint: reason };
}

// The view's query names, in its own order, are the form's and the query's fixed key order.
export function fieldsOf(spec: Spec, view: ReadView): Field[] {
  const fields = Object.entries(view.fields).map(([name, dest]) => {
    const parameter = spec.parameters.find((found) => found.dest === dest);
    if (!parameter) throw new Error(`${spec.leaf} has no parameter ${dest} for ${name}.`);
    return fromSpec(name, parameter, view.single.includes(name), view.optional.includes(name));
  });
  return [...fields, ...Object.entries(view.only).map(([name, reason]) => routeOnly(name, reason))];
}

function blankOf(field: Field): Value {
  if (field.kind === "bool") return false;
  return field.many ? [""] : "";
}

export function blank(fields: readonly Field[]): Values {
  return Object.fromEntries(fields.map((field) => [field.name, blankOf(field)]));
}

function given(text: string): boolean {
  return text.trim() !== "";
}

// An empty field is the CLI's omitted flag: the form never sends a default.
export function toQuery(fields: readonly Field[], values: Values): Query {
  const query: Query = {};
  for (const field of fields) {
    const value = values[field.name];
    if (value === true) query[field.name] = "true";
    else if (Array.isArray(value) && value.some(given)) query[field.name] = value.filter(given);
    else if (typeof value === "string" && given(value)) query[field.name] = value;
  }
  return query;
}

function problemOf(field: Field, value: Value): string | null {
  const items = (typeof value === "boolean" ? [] : [value].flat()).filter(given);
  if (field.required && !items.length) return `${field.label} is required.`;
  if (field.kind === "int" && !items.every((item) => INT.test(item.trim()))) return `${field.label} takes a whole number.`;
  if (field.kind === "float" && !items.every((item) => FLOAT.test(item.trim()))) return `${field.label} takes a number.`;
  return null;
}

// Presence and number syntax only: the server validates the rest.
export function problemsOf(fields: readonly Field[], values: Values): Record<string, string> {
  const problems: Record<string, string> = {};
  for (const field of fields) {
    const problem = problemOf(field, values[field.name]!);
    if (problem) problems[field.name] = problem;
  }
  return problems;
}

// A 422's sentence names a field in backticks, by its query name or by the value it was given.
export function namedField(detail: string, fields: readonly Field[], values: Values): string | null {
  const named = [...detail.matchAll(/`([^`]*)`/g)].map((match) => match[1]);
  const byName = fields.find((field) => named.includes(field.name));
  if (byName) return byName.name;
  const byValue = fields.find((field) => [values[field.name]].flat().some((item) => typeof item === "string" && named.includes(item)));
  return byValue ? byValue.name : null;
}

// A list detail's entries each lead with their field's name; a sentence goes whole under the field it names.
export function placed(detail: string, fields: readonly Field[], values: Values): Record<string, string> | null {
  const names = new Set(fields.map((field) => field.name));
  const entries = detail.split("; ").map((entry) => [entry.split(": ", 1)[0]!, entry] as const);
  if (entries.length > 1 || names.has(entries[0]![0])) {
    return entries.every(([name]) => names.has(name)) ? Object.fromEntries(entries) : null;
  }
  const named = namedField(detail, fields, values);
  return named ? { [named]: detail } : null;
}
