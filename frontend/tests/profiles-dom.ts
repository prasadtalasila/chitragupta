import { readFileSync } from "node:fs";
import path from "node:path";

import { vi } from "vitest";

import { PAUSE } from "@/profiles/useProblems";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";

import { answer } from "./corpus-data";
import { mountWithApp, type stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { stepsServer } from "./steps-data";

export const sampleText = (name: string) => readFileSync(path.resolve(__dirname, "..", "..", "assets", "profiles", "readers", "cards", `${name}.md`), "utf8");
export const MINE = "# Civil engineers\n\n## Reader\nBuilds bridges.\n\n## Use freely\n- calculus\n- statics\n\n## Explain at first use\n### software\n- broker\n";
export const LIST = "/profiles/readers/cards";

type Body = Record<string, string | null>;

interface File {
  text: string;
  sample: boolean;
}

const refusal = (message: string, status: number, reason: string) => answer({ refusal: { reason, message, exit_code: 1 } }, status);
const ENVELOPE = { command: "python -m chitragupta.profile card x", version: "1", notes: [] as string[] };

// The core's own problems, as far as these tests type any.
function problemsIn(text: string) {
  const stray = text.split("\n").flatMap((line, index) => (line.startsWith("stray") ? [{ line: index + 1, text: `\`${line}\` is not a bullet, \`- term\`` }] : []));
  return /## Reader\r?\n[^#\s]/.test(text) ? stray : [{ line: 1, text: "the card has no Reader" }, ...stray];
}

function digest(text: string): string {
  return [...text].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 0xffffffff, 7).toString(16).padStart(64, "0");
}

// The cards on the server's disk. `fail`: the next answer to a path, in place of its own. `hold`: keeps that answer back
// until the returned function lets it go.
export function cardServer(files: Record<string, File> = { mine: { text: MINE, sample: false }, ece: { text: sampleText("ece"), sample: true } }) {
  const asked: { path: string; body: Body }[] = [];
  const fail: Record<string, (() => unknown) | undefined> = {};
  const holds: Record<string, (() => void)[] | undefined> = {};
  const others = stepsServer({});
  const rest = others.getMockImplementation()! as (url: string, init?: RequestInit) => unknown;
  const row = (name: string) => {
    const { text, sample } = files[name]!;
    return { name, title: /^#\s+(\S.*?)\s*$/m.exec(text)?.[1] ?? name, reader: /## Reader\r?\n(.*?)\r?\n/.exec(text)?.[1] ?? "", sample, hides_sample: false, problems: problemsIn(text).length };
  };
  const missing = (name: string) => refusal(`There is no card named \`${name}\`.`, 404, "not_found");
  const used = (name: string) => `\`${name}\` is already the name of a card. Choose another name.`;

  function save({ name, text, expect }: Body) {
    const now = files[name!];
    if (!now && expect !== null) return refusal(`There is no card \`${name}\` to save over; it was moved or deleted.`, 409, "conflict");
    if (now && digest(now.text) !== expect) return refusal(`The card \`${name}\` changed since it was opened, so nothing was saved over it.`, 409, "conflict");
    if (problemsIn(text!).length) return refusal(`The card \`${name}\` has problems and was not saved.`, 422, "refused");
    files[name!] = { text: text!, sample: false };
    return answer({ name, path: `/p/${name}.md`, expect: digest(text!) });
  }

  function confirmed(route: string, body: Body) {
    const taken = route.endsWith("copy") && body.new_name! in files;
    const text = taken ? used(body.new_name!) : `This changes ${body.name}.`;
    return answer({ title: route.endsWith("copy") ? "Copy the card?" : "Delete the card?", text, details: [], choices: null, expect: "0".repeat(64), snapshot: false, action: "Delete", blocked: taken });
  }

  function written(verb: string, name: string) {
    return answer({ payload: { ...ENVELOPE, verb, name, path: `/p/${name}.md`, expect: "0".repeat(64) }, snapshot: null, gate: null });
  }

  const routes: Record<string, (body: Body, name: string) => unknown> = {
    "/api/profile/card/list": () => answer({ ...ENVELOPE, verb: "profile card list", cards: Object.keys(files).sort().map(row) }),
    "/api/profile/card/show": (_, name) => (files[name] ? answer({ ...ENVELOPE, verb: "profile card show", row: row(name), text: files[name].text, path: `/p/${name}.md`, expect: digest(files[name].text) }) : missing(name)),
    "/api/profile/card/check": (_, name) => answer({ ...ENVELOPE, verb: "profile card check", name, problems: problemsIn(files[name]!.text) }),
    "/api/profile/card/problems": ({ text }) => answer({ card: { title: "", reader: "", free: [], remind: [], explain: [], meanings: [], start: [], beliefs: [], chapters: "" }, problems: problemsIn(text!), sections: [] }),
    "/api/profile/card/save": save,
    "/api/profile/card/copy": ({ name, new_name }) => {
      files[new_name!] = { text: files[name!]!.text, sample: false };
      return written("profile card copy", new_name!);
    },
    "/api/profile/card/delete": ({ name }) => {
      delete files[name!];
      return written("profile card delete", name!);
    },
  };

  others.mockImplementation(((url: string, init?: RequestInit) => {
    const [at, query] = url.split("?") as [string, string | undefined];
    const body = (init?.body ? JSON.parse(String(init.body)) : {}) as Body & { route?: string; body?: Body };
    const route = at === "/api/confirm" && String(body.route).startsWith("/api/profile/") ? () => confirmed(body.route!, body.body as unknown as Body) : routes[at];
    if (!route) return rest(url, init);
    asked.push({ path: at, body });
    const own = () => route(body, new URLSearchParams(query).get("name") ?? "");
    const [planned, held] = [fail[at], holds[at]];
    delete fail[at];
    delete holds[at];
    if (held) return new Promise((done) => held.push(() => done((planned ?? own)())));
    return planned ? planned() : own();
  }) as never);
  function hold(at: string): () => Promise<void> {
    const held: (() => void)[] = (holds[at] = []);
    return async () => {
      held.forEach((settle) => settle());
      await shown();
    };
  }
  return { files, asked, fail, hold, digest, refusal, bodies: (at: string) => asked.filter((one) => one.path === at).map((one) => one.body) };
}

export async function profilesAt(observer: ReturnType<typeof stubResizeObserver>, at: string, width = 1440) {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await shown();
  return mounted;
}

export async function shown(): Promise<void> {
  await vi.dynamicImportSettled();
  await settle();
  await settle();
}

export const find = <T extends HTMLElement = HTMLElement>(selector: string) => document.querySelector<T>(selector)!;
export const all = (selector: string) => [...document.querySelectorAll<HTMLElement>(selector)];
export const words = (selector: string) => all(selector).map((found) => found.textContent!.replace(/\s+/g, " ").trim());
export const markdown = () => find<HTMLTextAreaElement>("[data-card-markdown]");
export const field = (label: string) => find<HTMLTextAreaElement>(`[data-section-field="${label}"]`);
export const terms = (list: string) => words(`[data-terms="${list}"] [data-term] > span`);
export const box = (list: string) => find<HTMLInputElement>(`[name="add-${list}"]`);

export async function press(found: HTMLElement): Promise<void> {
  found.click();
  await shown();
}

export async function type(into: HTMLInputElement | HTMLTextAreaElement, value: string): Promise<void> {
  into.value = value;
  into.dispatchEvent(new Event("input", { bubbles: true }));
  await settle();
}

export async function submit(within: HTMLElement): Promise<void> {
  within.closest("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await shown();
}

export async function mode(name: "sections" | "markdown"): Promise<void> {
  await press(find(`[data-card-mode="${name}"]`));
}

export async function turnEnds(): Promise<void> {
  const agent = useAgentStore();
  agent.items.push({ kind: "end", key: agent.items.length + 100, agent: null, stop: "end_turn" } as never);
  await shown();
}

export const CARD = `${LIST}/mine`;
export const SAVE = "/api/profile/card/save";
export const save = () => press(find("[data-card-save]"));
export const state = () => words("[data-card-state]")[0];
export const alerts = () => words('[data-card-editor] > [role="alert"]');
export const listed = () => words("[data-card-problems] li");
export const pressed = () => all("[data-card-mode][aria-pressed=true]").map((found) => found.dataset.cardMode);

export async function add(list: string, term: string): Promise<void> {
  await type(box(list), term);
  await submit(box(list));
}

export async function paused(): Promise<void> {
  await new Promise((done) => setTimeout(done, PAUSE + 20));
  await shown();
}
