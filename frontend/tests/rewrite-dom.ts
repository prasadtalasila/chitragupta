import { EditorView } from "@codemirror/view";
import { expect, vi } from "vitest";
import { h, ref } from "vue";

import type { ActionRow } from "@/api/generated/draft/actions/list";
import { buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { answer } from "./corpus-data";
import { expectFolded, mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { GATE } from "./steps-data";

export const DRAFT = "content/drafts/dt-overview/survey.md";
export const CHAPTER = "content/drafts/dt-overview/chapter.tex";
export const OPENED = "e".repeat(64);
export const ID = "0123456789abcdef";
export const TEXT = "# Twins\n\nIt \u{1F600} drifts slowly [@sample_dt_sync_2023]. It ends here.\n\nThen more words.\n";
export const TEX = "\\section{Twins}\n\nIt drifts slowly \\citep{sample_dt_sync_2023}. It ends here.\n";
export const REFUSED = "These words are in the draft more than once. Select more of the paragraph.";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const builtIn = (id: string, label: string, instruction: string): ActionRow => ({ id, label, instruction, built_in: true, changed: false });
export const TIGHTEN = builtIn("tighten", "Tighten", "Say the same in fewer words.");
export const BUILT_IN = [TIGHTEN, builtIn("clarify", "Clarify", "Make this clear."), builtIn("ground", "Add citation", "Support this claim.")];
export const mine = (name: string, instruction = "Lead with the numbers."): ActionRow => ({ id: name, label: name, instruction, built_in: false, changed: false });

type Reply = () => Promise<unknown>;
export const refusal = (message: string, status = 409) => answer({ refusal: { reason: "conflict", message, exit_code: 1 } }, status);

export const world = {
  rows: [...BUILT_IN] as ActionRow[],
  replies: {} as Record<string, Reply[]>,
  sent: [] as { path: string; body: Record<string, unknown> }[],
};

export const sentTo = (path: string) => world.sent.filter((one) => one.path === path).map((one) => one.body);

function listed(verb: string) {
  return answer({ command: "c", version: "1", notes: [], verb: `draft actions ${verb}`, actions: world.rows });
}

const SERVED: Record<string, (path: string, body: Record<string, string>) => Promise<unknown>> = {
  "/api/draft/text?": (path) => answer({ draft: DRAFT, text: path.includes("chapter") ? TEX : TEXT, expect: OPENED }),
  "/api/draft/text": () => answer({ draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false }),
  "/api/draft/dossier/file?": () => answer({ draft: DRAFT, name: "scope.md", text: TEXT, expect: OPENED, editable: true }),
  "/api/draft/style": () => answer({ command: "c", version: "1", notes: [], verb: "draft style", notice: "n", view: "live", warnings: [], drafts: [] }),
  "/api/draft/actions/list": () => listed("list"),
  "/api/draft/actions/save": (_, { name, instruction }) => {
    const at = world.rows.findIndex((row) => row.label === name);
    if (at < 0) world.rows = [...world.rows, mine(name!, instruction)];
    else world.rows = world.rows.with(at, { ...world.rows[at]!, instruction: instruction!, changed: world.rows[at]!.built_in });
    return listed("save");
  },
  "/api/draft/actions/delete": (_, { name }) => {
    world.rows = world.rows.flatMap((row) => (row.id !== name ? [row] : (BUILT_IN.find((one) => one.id === name) ?? [])));
    return listed("delete");
  },
  "/api/agent/rewrite": () => answer({ id: ID }, 202),
};

export function setUp(): void {
  withToken();
  buffers.clear();
  Object.assign(world, { rows: [...BUILT_IN], replies: {}, sent: [] });
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init: RequestInit) => {
      const body = init.body ? JSON.parse(String(init.body)) : {};
      if (init.body) world.sent.push({ path, body });
      const key = Object.keys(SERVED).find((known) => path.startsWith(known));
      const planned = world.replies[path]?.shift();
      if (planned) return planned();
      return key ? SERVED[key]!(path, body) : new Promise(() => undefined);
    }),
  );
}

export function tearDown(): void {
  document.getSelection()!.removeAllRanges();
  expectFolded();
  unmountAll();
}

export async function opened(start: Mode = "edit", props: Record<string, unknown> = {}) {
  const observer = stubResizeObserver();
  const mode = ref<Mode>(start);
  await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: mode.value, ...props, onMode: (next: Mode) => (mode.value = next) }, { toolbar: () => h("p") }) }, {}, "/drafts/dt-overview/survey");
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  useConnectionStore().link = "connected";
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION } });
  await vi.waitFor(() => expect(document.querySelector(start === "read" ? "[data-read] h1" : ".cm-content")).not.toBeNull());
  await settle();
  return { agent, mode, observer };
}

export function view(): EditorView {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
}

export async function select(words: string): Promise<void> {
  const from = view().state.doc.toString().indexOf(words);
  view().focus();
  view().dispatch({ selection: { anchor: from, head: from + words.length } });
  await settle();
}

export const selected = () => view().state.sliceDoc(view().state.selection.main.from, view().state.selection.main.to);
export const bar = () => document.querySelector<HTMLElement>("[data-selection-bar]");
export const form = () => document.querySelector<HTMLElement>("[data-rewrite-form]");
export const text = (found: Element | null) => found!.textContent!.replace(/\s+/g, " ").trim();
export const names = (within: Element | null) => [...within!.querySelectorAll("button")].map((found) => found.getAttribute("aria-label") ?? text(found));
export const button = (within: Element | null, name: string) => [...within!.querySelectorAll("button")].find((found) => (found.getAttribute("aria-label") ?? text(found)) === name)!;

export async function press(within: Element | null, name: string): Promise<void> {
  button(within, name).click();
  await settle();
}

export async function write(selector: string, value: string): Promise<void> {
  const box = form()!.querySelector<HTMLInputElement | HTMLTextAreaElement>(selector)!;
  box.value = value;
  box.dispatchEvent(new Event("input"));
  await settle();
}

export const value = (selector: string) => form()!.querySelector<HTMLInputElement | HTMLTextAreaElement>(selector)!.value;

export function deferred() {
  let done!: (reply: Promise<unknown>) => void;
  const promise = new Promise<unknown>((resolve) => (done = resolve));
  return { reply: () => promise, done };
}

export async function open(name: string, ...saved: string[]) {
  world.rows.push(...saved.map((one) => mine(one)));
  const found = await opened();
  await select("ends here");
  await press(bar(), name);
  return found;
}

export const alertOf = () => text(form()!.querySelector("[role=alert]"));

export async function tick(): Promise<void> {
  form()!.querySelector<HTMLInputElement>("[data-own-keep]")!.click();
  await settle();
}
