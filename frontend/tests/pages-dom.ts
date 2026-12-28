import { vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";

import { find, shown } from "./checks-dom";
import { answer } from "./corpus-data";
import { mountWithApp, type stubResizeObserver } from "./helpers";
import { GATE, stepsServer, type StepsPlan } from "./steps-data";

export { all, find, press, shown, words } from "./checks-dom";

export type Body = Record<string, unknown>;
export type Reply = (path: string, body: Body) => unknown;

export const ENVELOPE = { command: "c", version: "1", notes: [] };
export const PASSES = { ...GATE, verb: "draft gate" };
export const wrote = (payload: object, gate: unknown = null) => answer({ payload: { ...ENVELOPE, ...payload }, snapshot: null, gate });
export const refused = (message: string, status = 422, reason = "refused") => answer({ refusal: { reason, message, exit_code: 1 } }, status);

// `replies`: by the start of the path, in order; the rest is what every draft's page asks.
export async function pageAt(observer: ReturnType<typeof stubResizeObserver>, query: string, replies: Record<string, Reply>, steps: StepsPlan = {}) {
  const fetcher = stepsServer(steps);
  const answered = fetcher.getMockImplementation()! as Reply;
  fetcher.mockImplementation(((path: string, init?: RequestInit) => {
    const body = init?.body ? (JSON.parse(String(init.body)) as Body) : {};
    const own = Object.entries(replies).find(([start]) => path.startsWith(start));
    return own ? own[1](path, body) : answered(path, init as never);
  }) as never);
  const mounted = await mountWithApp(AppShell, {}, `/drafts/dt-overview/survey?${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  await shown();
  const calls = () => fetcher.mock.calls as unknown as [string, RequestInit | undefined][];
  const asked = (part: string) => calls().map(([path]) => path).filter((path) => path.includes(part));
  const bodies = (path: string) => calls().filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init!.body)) as Body);
  return { ...mounted, fetcher, asked, bodies };
}

export async function confirm(): Promise<void> {
  await vi.waitFor(() => {
    if (!find("[data-confirm-go]:not([disabled])")) throw new Error("not asked yet");
  }, { timeout: 2000 });
  find("[data-confirm-go]").click();
  await shown();
}

export const button = (name: string, within: ParentNode = document) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent!.replace(/\s+/g, " ").trim() === name)!;

export async function unfold(selector: string): Promise<void> {
  const more = find<HTMLDetailsElement>(selector);
  more.open = true;
  more.dispatchEvent(new Event("toggle"));
  await shown();
}
