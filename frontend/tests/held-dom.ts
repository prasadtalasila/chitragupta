import { EditorView } from "@codemirror/view";
import { vi } from "vitest";

import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { answer } from "./corpus-data";
import { binding } from "./draft-dom";
import type { stubResizeObserver } from "./helpers";
import { all, find, pageAt, press, type Reply, shown, words } from "./pages-dom";
import { DRAFT, stepsAnswer, stepsEntry, type StepsPlan } from "./steps-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

export const HELD = "The agent is writing this draft. Take it back to edit it.";
export const NOTHING = "";
const TEXTS: Record<string, string> = { [NOTHING]: "# Twins\n\nOne.\n\nTwo.\n", "scope.md": "# Scope\n\nBroad.\n", "outline.md": "# Outline\n\n## One\n", "sections.md": "# Sections\n", "steering.md": "# Steering\n" };
export const disk = { files: { ...TEXTS }, elsewhere: false, conflict: null as string | null };

export function reset(): void {
  Object.assign(disk, { files: { ...TEXTS }, elsewhere: false, conflict: null });
}

const fingerprint = (text: string) => [...text].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 0xffffffff, 7).toString(16).padStart(64, "0");

const save: Reply = (_path, body) => {
  const name = (body.name as string | undefined) ?? NOTHING;
  if (disk.conflict === name || body.expect !== fingerprint(disk.files[name]!)) return answer({ refusal: { reason: "conflict", message: "This file changed on disk since you opened it, perhaps by the agent or in a terminal.", exit_code: 1 } }, 409);
  disk.files[name] = body.text as string;
  const saved = { draft: DRAFT, expect: fingerprint(disk.files[name]!), snapshot: null, agent_bound: false };
  const file = { path: DRAFT, ok: true, citations: 0, unknown: [], outside: null, said: "No citation." };
  return answer(name === NOTHING ? { ...saved, gate: { verb: "draft gate", command: "c", version: "1", notes: [], problem: null, files: [file] } } : { ...saved, name });
};

export const REPLIES: Record<string, Reply> = {
  "/api/draft/text?": () => answer({ draft: DRAFT, text: disk.files[NOTHING], expect: fingerprint(disk.files[NOTHING]!), ...(disk.elsewhere ? { agent_bound: true } : {}) }),
  "/api/draft/text": save,
  "/api/draft/dossier/file?": (path) => {
    const name = new URLSearchParams(path.split("?")[1]).get("name")!;
    return answer({ draft: DRAFT, name, text: disk.files[name], expect: fingerprint(disk.files[name]!), editable: true });
  },
  "/api/draft/dossier/file": save,
};

export function own(draft: string | null): void {
  useAgentStore().$patch({ session: { ...SESSION, binding: draft === null ? null : binding(draft) } });
}

export async function hold(draft: string | null = DRAFT): Promise<void> {
  own(draft);
  await shown();
  await shown();
}

export async function draftAt(observer: ReturnType<typeof stubResizeObserver>, query: string, more: Record<string, Reply> = {}, stage: "skeleton" | "draft" = "draft") {
  const plan: StepsPlan = { steps: stepsAnswer(stepsEntry({ stage, skeleton: stage === "skeleton" })) };
  const page = await pageAt(observer, query, { ...more, ...REPLIES, ...more }, plan);
  own(null);
  await shown();
  const pane = find("[data-pane=step]");
  if (pane) observer.resize(pane, 1200);
  await shown();
  return page;
}

export const mode = (name: string) => find(`[data-tool][data-mode=${name}]`);
export const pressed = () => all("[data-tool][data-mode][aria-pressed=true]").map((found) => found.dataset.mode);
export const inactive = (name: string) => mode(name).getAttribute("aria-disabled") === "true";
export const reason = () => words(find("[data-held]"));
export const readText = () => words(find("[data-read-side]"));
export const editing = () => find("[data-edit-side]");
export const toast = () => words(find("[data-toast] span"));

export async function editor(): Promise<EditorView> {
  return vi.waitFor(() => {
    const found = EditorView.findFromDOM(find(".cm-editor"));
    if (!found) throw new Error("no editor yet");
    return found;
  }, { timeout: 5000 });
}

export async function type(words: string): Promise<void> {
  (await editor()).dispatch({ changes: { from: 0, insert: words } });
  await shown();
}

export async function toggle(): Promise<void> {
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "E", code: "KeyE", ctrlKey: true, shiftKey: true, bubbles: true, cancelable: true }));
  await shown();
}

export async function open(name: "read" | "edit" | "split"): Promise<void> {
  await press(`[data-tool][data-mode=${name}]`);
}

// The page's two-second timers, run by hand: jsdom draws its frames with setInterval, so no fake clock stands in.
export const ticks = new Map<unknown, () => void>();
export function timed(): void {
  const [set, clear] = [globalThis.setInterval, globalThis.clearInterval];
  vi.spyOn(globalThis, "setInterval").mockImplementation(((tick: () => void, every: number) => {
    const timer = set(every === 2000 ? () => undefined : tick, every);
    if (every === 2000) ticks.set(timer, tick);
    return timer;
  }) as never);
  vi.spyOn(globalThis, "clearInterval").mockImplementation((timer) => {
    ticks.delete(timer);
    clear(timer);
  });
}

export async function later(): Promise<void> {
  for (const tick of [...ticks.values()]) tick();
  await shown();
  await shown();
}
