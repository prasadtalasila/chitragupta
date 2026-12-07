import { labelOf } from "@/commands/report";

const ENVELOPE = new Set(["verb", "command", "version"]);
const LINES = ["notes", "lines"];
const INDENT = "  ";

type Bag = Record<string, unknown>;

function isBag(value: unknown): value is Bag {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function scalar(value: unknown): string {
  if (value === null || value === undefined) return "—";
  return typeof value === "string" ? value : JSON.stringify(value);
}

function inline(value: unknown): string {
  if (isBag(value)) return Object.entries(value).map(([key, item]) => `${labelOf(key)}: ${inline(item)}`).join(", ");
  if (Array.isArray(value)) return value.length ? value.map(inline).join(", ") : "—";
  return scalar(value);
}

function field(key: string, value: unknown, depth: number): string[] {
  const pad = INDENT.repeat(depth);
  const label = `${pad}${labelOf(key)}:`;
  if (isBag(value)) return [label, ...Object.entries(value).flatMap(([inner, item]) => field(inner, item, depth + 1))];
  if (Array.isArray(value) && value.some((item) => isBag(item) || Array.isArray(item))) {
    return [label, ...value.map((item) => `${pad}${INDENT}${inline(item)}`)];
  }
  return [`${label} ${inline(value)}`];
}

// `python -m chitragupta.<layer> …` as a person types it, without the `--json` only the webapp asks for.
export function shellCommand(command: string): string {
  return command.replace(/^python -m chitragupta(?:\.(\S+))?(?=\s|$)/, (_, layer?: string) => (layer ? `chitragupta ${layer}` : "chitragupta")).replace(/\s+--json$/, "");
}

// A payload as plain text built from its own fields: no verb is special-cased, and the CLI's renderers are not used.
export function consoleText(answer: object): string {
  const payload = answer as Bag;
  const listed = LINES.filter((key) => Array.isArray(payload[key]));
  const lines = listed.flatMap((key) => (payload[key] as unknown[]).map(inline));
  const rest = Object.entries(payload).filter(([key]) => !ENVELOPE.has(key) && !listed.includes(key));
  return [...lines, ...rest.flatMap(([key, value]) => field(key, value, 0))].join("\n");
}

// A route's verb, from its path: `/api/draft/gate` is `draft gate`.
export function verbOf(route: string): string {
  return route.replace(/^\/api\//, "").split("/").join(" ");
}
