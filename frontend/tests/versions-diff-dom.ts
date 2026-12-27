import { expect, vi } from "vitest";
import { nextTick } from "vue";

import { useAgentStore } from "@/stores/agent";

import { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { DIFFED, DRAFT, REDLINED, type StepsPlan } from "./steps-data";
import { stepsAt } from "./steps-dom";
import { HISTORY, versionEntry, versions } from "./versions-data";

export const DIFF = "/api/draft/diff";
export const REDLINE = "/api/draft/diff/redline";
export const REPORT = DIFFED.report_file;
export const PDF = REDLINED.redline;
export const MADE = { ...REDLINED, report_file: REPORT };
export const SAME = { ...DIFFED, has_changes: false };
export const CHANGES = "# Changes since 1 — review copy\n\n4 words changed in 1 of 2 sections\n\n## Sections\n\n- changed: 2. Two\n";
export const NONE = "# Changes since 1 — review copy\n\nNo changes.\n";
export const FIRST = "001-before-the-review";
export const LIST = [versionEntry(1, { label: "before the review" }), ...HISTORY.slice(1)];
export const REFUSED = { status: 422, body: { refusal: { reason: "refused", message: "latexdiff is not installed.", exit_code: 1 } } };

export const find = <T extends HTMLElement = HTMLButtonElement>(selector: string) => document.querySelector<T>(selector)!;
export const diff = (name = FIRST) => find(`[data-version="${name}"] [data-version-diff]`);
export const card = () => find<HTMLElement>("[data-change-report]");
export const heading = () => find<HTMLElement>("[data-change-report] h3");
export const pdf = () => find("[data-change-pdf]");
export const download = () => find("[data-change-download]");
export const alerts = (within = "[data-versions]") => [...document.querySelectorAll(`${within} [role="alert"]`)].map((found) => found.textContent);
export const body = () => find<HTMLElement>("[data-change-report] [data-read]").textContent;

export async function at(observer: ReturnType<typeof stubResizeObserver>, plan: StepsPlan = {}) {
  const whole: StepsPlan = Object.assign(plan, { versions: plan.versions ?? versions(LIST), outputs: { [REPORT]: CHANGES, [PDF]: "%PDF", ...plan.outputs }, writes: { [REDLINE]: { status: 200, body: MADE }, ...plan.writes } });
  const found = await stepsAt(observer, 1440, whole, "?step=versions");
  const bodies = (path: string) => found.fetcher.mock.calls.filter(([asked]) => asked === path).map((call) => JSON.parse(String((call as unknown as [string, RequestInit])[1].body)));
  return { ...found, plan: whole, bodies };
}

export async function press(button: HTMLButtonElement): Promise<void> {
  button.focus();
  button.click();
  await nextTick();
  await vi.waitFor(() => expect(find("[data-versions]").hasAttribute("aria-busy")).toBe(false));
  await vi.dynamicImportSettled();
  await settle();
}

export function held(fetcher: Awaited<ReturnType<typeof at>>["fetcher"], route: string): () => void {
  const answered = fetcher.getMockImplementation()!;
  const waiting: (() => void)[] = [];
  let released = 0;
  const turn = () => (released ? Promise.resolve(void (released -= 1)) : new Promise<void>((free) => waiting.push(free)));
  fetcher.mockImplementation((path) => (path === route ? turn().then(() => answered(path)) : answered(path)));
  return () => (waiting.length ? waiting.shift()!() : void (released += 1));
}

const rollback = { draft: DRAFT, version: "001", saved_as: "002", restored: [] };

export function agentWrote(): void {
  useAgentStore().items.push({ kind: "rollback", id: 1, rollback } as never);
}
