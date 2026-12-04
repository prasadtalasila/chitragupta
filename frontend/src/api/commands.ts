import { getPayload, type Validator } from "@/api/client";
import type { Query } from "@/commands/fields";
import type { ReadView } from "@/commands/specs";

export type Payload = Record<string, unknown>;

const ROOT = "./generated/";

// Lazy, one chunk per leaf: together the validators weigh more than the whole initial page.
const VALIDATORS = import.meta.glob<Validator<Payload>>(
  ["./generated/**/*.validate.js", "!./generated/api/**", "!./generated/refusal.validate.js"],
  { import: "default" },
);

function url(path: string, query: Query): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) for (const item of [value].flat()) params.append(name, item);
  const search = params.toString();
  return search ? `${path}?${search}` : path;
}

export function validatorFor(leaf: string): Promise<Validator<Payload>> {
  const load = VALIDATORS[`${ROOT}${leaf.split(" ").join("/")}.validate.js`];
  if (!load) return Promise.reject(new Error(`No schema for ${leaf}.`));
  return load();
}

export async function getView(view: ReadView, query: Query): Promise<Payload> {
  return getPayload(url(view.path, query), await validatorFor(view.leaf));
}
