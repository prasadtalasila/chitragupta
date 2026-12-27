import { vi } from "vitest";

import type { DossierStylePayload } from "@/api/generated/draft/dossier/style";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { answer } from "./corpus-data";
import { all, find, press, shown, words } from "./checks-dom";
import { mountWithApp, type stubResizeObserver } from "./helpers";
import { FROM, learnt, LEARNT_PATH, NOTE, noteOf } from "./learnt-style-data";
import { style, TEXT } from "./style-cards-data";
import { DRAFT, stepsServer, type StepsPlan } from "./steps-data";

export { all, find, press, shown, words };

export interface Refused {
  status: number;
  reason: string;
  message: string;
}

export interface StylePlan {
  style: unknown;
  text: string;
  expect: string;
  learnt: DossierStylePayload | Refused;
  measured: DossierStylePayload;
  // By path, the refusal it answers with.
  refused: Record<string, Refused>;
  steps: StepsPlan;
}

const GATED = { verb: "draft gate", command: "c", version: "1", notes: [], problem: null, files: [{ path: DRAFT, ok: true, citations: 2, unknown: [], outside: null, said: "All 2 citations are found." }] };
const ENVELOPE = { command: "c", version: "1", notes: [] };
const row = (id: string) => ({ id, rule: "Vale.Spelling", match: "twin", sentence: "the twin", reason: null, date: "2026-12-26", by: "person" });

export const no = ({ status, reason, message }: Refused) => answer({ refusal: { reason, message, exit_code: 1 } }, status);

type Body = Record<string, unknown>;

export const WRITES: Record<string, (body: Body, plan: StylePlan) => unknown> = {
  "/api/draft/style/fix": () => ({ payload: { ...ENVELOPE, verb: "draft style fix", draft: DRAFT, changed: [], skipped: [], snapshot: "007-style-fix", gate: GATED, by: "person" }, snapshot: null, gate: null }),
  "/api/draft/style/dismiss": (body) => ({ payload: { ...ENVELOPE, verb: "draft style dismiss", draft: DRAFT, dismissed: { ...row(String(body.id)), reason: (body.reason as string | undefined) ?? null } }, snapshot: null, gate: null }),
  "/api/draft/style/restore": (body) => ({ payload: { ...ENVELOPE, verb: "draft style restore", draft: DRAFT, restored: row(String(body.id)) }, snapshot: null, gate: null }),
  [FROM]: (_body, plan) => ({ payload: plan.measured, snapshot: null, gate: null }),
};

export function styleServer(given: Partial<StylePlan> = {}) {
  const plan: StylePlan = Object.assign({ style: style(), text: TEXT, expect: "e".repeat(64), learnt: learnt(), measured: learnt({ check: false, note_states: {} }), refused: {}, steps: {} }, given);
  const fetcher = stepsServer(plan.steps);
  const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => ReturnType<typeof answer>;
  fetcher.mockImplementation(((path: string, init?: RequestInit) => {
    const refused = Object.entries(plan.refused).find(([start]) => path.startsWith(start));
    if (refused) return no(refused[1]);
    if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: plan.text, expect: plan.expect });
    if (path.startsWith("/api/draft/style?")) return answer(plan.style);
    if (path.startsWith(LEARNT_PATH)) return "status" in plan.learnt ? no(plan.learnt) : answer(plan.learnt);
    if (path.startsWith(NOTE)) return answer(noteOf(new URLSearchParams(path.split("?")[1]).get("citekey")!));
    if (path in WRITES) return answer(WRITES[path]!(JSON.parse(String(init!.body)) as Body, plan));
    return answered(path, init);
  }) as never);
  return { fetcher, plan };
}

export async function styleAt(observer: ReturnType<typeof stubResizeObserver>, given: Partial<StylePlan> = {}, query = "", binding: string | null = null) {
  const { fetcher, plan } = styleServer(given);
  const mounted = await mountWithApp(AppShell, {}, `/drafts/dt-overview/survey?step=style${query}`);
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION, binding: binding === null ? null : { draft: binding } } as never, problem: null });
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  await shown();
  const asked = (part: string) => fetcher.mock.calls.map(([path]) => String(path)).filter((path) => path.includes(part));
  const bodies = (path: string) => (fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init.body)) as Body);
  return { ...mounted, fetcher, plan, asked, bodies, agent };
}

export const button = (name: string, within: ParentNode = document) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => words(found) === name)!;
export const finding = (id: string) => find(`[data-style-finding="${id}"]`);
export const chips = () => all("[data-chip]").map((chip) => words(chip)!.replace(/✕$/, ""));
export const tab = (name: string) => all("[role=tab]").find((found) => words(found) === name)!;

export async function confirm(): Promise<void> {
  await vi.waitFor(() => {
    if (!find("[data-confirm-go]:not([disabled])")) throw new Error("not asked yet");
  }, { timeout: 2000 });
  find("[data-confirm-go]").click();
  await shown();
}

export async function checked(): Promise<void> {
  await press("[data-style-check]");
  await vi.waitFor(() => {
    if (words(find("[data-style-check]")) !== "Check again") throw new Error("still checking");
  });
}

export async function type(target: HTMLInputElement, value: string): Promise<void> {
  target.value = value;
  target.dispatchEvent(new Event("input"));
  await shown();
}
