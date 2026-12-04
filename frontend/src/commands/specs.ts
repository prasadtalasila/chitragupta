export type Kind = "str" | "path" | "int" | "float" | "bool";

export interface Parameter {
  dest: string;
  flag: string | null;
  kind: Kind;
  many: boolean;
  required: boolean;
  choices: (string | number)[] | null;
  default: unknown;
  default_from: "config" | null;
  help: string | null;
}

export interface Spec {
  leaf: string;
  help: string;
  parameters: Parameter[];
}

export interface ReadView {
  path: string;
  leaf: string;
  fields: Record<string, string>;
  only: Record<string, string>;
  single: string[];
  optional: string[];
}

export interface WriteView extends ReadView {
  label: string;
  files: string[];
  unprinted: string[];
  beside: boolean;
  // A tier-4 route, posted only through its confirmation.
  confirm: boolean;
}

const ROOT = "../api/generated/params/";

// Lazy: each spec is its own chunk, so the Commands screen loads only the ones it shows.
const SPECS = import.meta.glob<Spec>(
  ["../api/generated/params/**/*.json", "!../api/generated/params/read-views.json", "!../api/generated/params/write-views.json"],
  { import: "default" },
);
const VIEWS = import.meta.glob<ReadView[]>("../api/generated/params/read-views.json", { import: "default", eager: true });
const WRITES = import.meta.glob<WriteView[]>("../api/generated/params/write-views.json", { import: "default", eager: true });

export const READ_VIEWS: ReadView[] = Object.values(VIEWS).flat();
export const WRITE_VIEWS: WriteView[] = Object.values(WRITES).flat();

export function writeView(path: string): WriteView {
  return WRITE_VIEWS.find((view) => view.path === path)!;
}

export function specFor(leaf: string): Promise<Spec> {
  const load = SPECS[`${ROOT}${leaf.split(" ").join("/")}.json`];
  if (!load) return Promise.reject(new Error(`No parameter spec for ${leaf}.`));
  return load();
}
