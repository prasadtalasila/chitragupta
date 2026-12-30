import { vi } from "vitest";

import type { CheckAuthor, CheckFinding, CheckResult, OtherReport, ReviewResultsPayload } from "@/api/generated/review/results";
import AppShell from "@/shell/AppShell.vue";

import { answer } from "./corpus-data";
import { mountWithApp, type stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT, KEY, stepsServer, type StepsPlan } from "./steps-data";

export const FILED = "2026-12-20T10:00:00+00:00";

export function finding(id: string, fields: Partial<CheckFinding> = {}): CheckFinding {
  return { id, line: 7, section: "1. One", citekey: null, text: `Sentence ${id}`, note: `Note ${id}`, ...fields };
}

export function check(aid: string, fields: Partial<CheckResult> = {}): CheckResult {
  return { aid, said: `The ${aid} result.`, modified: FILED, read: null, stale: false, slow: false, needs: null, chosen: null, files: { md: `content/review/dt-overview/survey.${aid}.md`, json: `content/review/dt-overview/survey.${aid}.json` }, findings: [], authors: [], ...fields };
}

export function authorOf(author: string, words: number, share: string, fields: Partial<CheckAuthor> = {}): CheckAuthor {
  return { author, words, equations: 0, code: 0, figures: 0, kept: words, share, note: null, ...fields };
}

export const authorshipCheck = () => check("authorship");

export const NOT_RUN = { said: null, modified: null, files: {} };

export function checksOf(): CheckResult[] {
  return [
    check("provenance", NOT_RUN),
    check("support", { slow: true }),
    check("quotation"),
    check("coverage", { stale: true }),
    check("verbatim", { slow: true, stale: true }),
    check("uncited"),
    check("synthesis"),
    check("authorship", NOT_RUN),
  ];
}

export interface ChecksPlan {
  checks: CheckResult[];
  // The findings each check answers with, once it is the one asked for.
  findings: Record<string, CheckFinding[]>;
  refused: Record<string, unknown>;
  authors: CheckAuthor[];
  others: OtherReport[];
  // When the next run files its report.
  filed: string;
  steps: StepsPlan;
  unread: boolean;
  // What a run says of the PDF it could not make.
  skipped: string;
  outputs: Record<string, string>;
  // Answers to other reads, by the start of their address: a payload, or a refusal's words.
  reads: Record<string, unknown>;
}

const WRITE = /^\/api\/review\/(provenance|digest|[a-z/]+?\/write)$/;

export const isWrite = (route: string) => WRITE.test(route);

export function aidOf(route: string): string {
  return route.replace("/api/review/", "").split("/")[0]!;
}

function written(plan: ChecksPlan, route: string, body: { formats?: unknown }) {
  const aid = aidOf(route);
  if (plan.refused[aid]) return answer({ refusal: { reason: "refused", message: plan.refused[aid], exit_code: 1 } }, 422);
  const all = !body.formats;
  const pdf: Record<string, string> = all && plan.skipped === "" ? { pdf: `content/review/dt-overview/survey.${aid}.pdf` } : {};
  const filed = (each: CheckResult) => check(aid, { slow: each.slow, needs: each.needs, modified: plan.filed, said: `The new ${aid} result.`, files: { ...pdf, ...check(aid).files } });
  plan.checks = plan.checks.map((each) => (each.aid === aid ? filed(each) : each));
  return answer({ verb: "review x", command: `python -m chitragupta.review ${aid} x`, version: "1", notes: all && plan.skipped ? ["The report was filed.", plan.skipped] : [], written: {} });
}

function results(plan: ChecksPlan, path: string) {
  if (plan.unread) return answer({ detail: "boom" }, 500);
  const aid = new URLSearchParams(path.split("?")[1]).get("aid");
  const checks = plan.checks.map((each) => ({ ...each, findings: each.aid === aid ? (plan.findings[each.aid] ?? []) : [], authors: each.aid === aid && aid === "authorship" ? plan.authors : [] }));
  const payload: ReviewResultsPayload = { verb: "review results", command: "c", version: "1", notes: [], draft: DRAFT, checks, others: plan.others };
  return answer(payload);
}

export function checksServer(given: Partial<ChecksPlan> = {}) {
  const plan: ChecksPlan = Object.assign({ checks: checksOf(), findings: {}, refused: {}, unread: false, skipped: "", outputs: {}, authors: [], others: [], filed: FILED, steps: {}, reads: {} }, given);
  const fetcher = stepsServer(Object.assign(plan.steps, { outputs: plan.outputs }));
  const answered = fetcher.getMockImplementation()!;
  fetcher.mockImplementation((path: string, init?: RequestInit) => {
    if (path.startsWith("/api/review/results?")) return results(plan, path);
    const read = Object.keys(plan.reads).find((start) => path.startsWith(start));
    if (read) return typeof plan.reads[read] === "string" ? answer({ refusal: { reason: "refused", message: plan.reads[read], exit_code: 1 } }, 422) : answer(plan.reads[read]);
    if (WRITE.test(path)) return written(plan, path, JSON.parse(String(init!.body)) as { formats?: unknown });
    return answered(path);
  });
  return { fetcher, plan };
}

export async function shown(): Promise<void> {
  for (let round = 0; round < 2; round += 1) {
    await vi.dynamicImportSettled();
    await settle();
  }
}

export async function checksAt(observer: ReturnType<typeof stubResizeObserver>, given: Partial<ChecksPlan> = {}, query = "", width = 1440) {
  const { fetcher, plan } = checksServer(given);
  const mounted = await mountWithApp(AppShell, {}, `/drafts/dt-overview/survey?step=checks${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await shown();
  observer.resize(document.querySelector("[data-checks]")!, width < 900 ? width - 24 : 820);
  await shown();
  const asked = (part: string) => fetcher.mock.calls.map(([path]) => String(path)).filter((path) => path.includes(part));
  const bodies = (path: string) => fetcher.mock.calls.filter(([found]) => found === path).map((call) => JSON.parse(String((call as unknown as [string, RequestInit])[1].body)));
  return { ...mounted, fetcher, plan, asked, bodies };
}

// Answers to `route` are kept back until released.
export function held(fetcher: ReturnType<typeof checksServer>["fetcher"], route: string): () => void {
  const answered = fetcher.getMockImplementation()!;
  let release: () => void = () => undefined;
  const waiting = new Promise<void>((free) => (release = free));
  const passed = answered as (path: string, init?: RequestInit) => ReturnType<typeof answered>;
  fetcher.mockImplementation((path: string, init?: RequestInit) => (path === route ? waiting.then(() => passed(path, init)) : passed(path, init)));
  return () => release();
}

export const find = <T extends HTMLElement = HTMLElement>(selector: string) => document.querySelector<T>(selector)!;
export const all = (selector: string) => [...document.querySelectorAll<HTMLElement>(selector)];
export const words = (element: Element | null | undefined) => element?.textContent?.replace(/\s+/g, " ").trim() ?? null;
export const row = (aid: string) => find<HTMLButtonElement>(`[data-check="${aid}"]`);
export const open = () => find("[data-check-detail]")?.dataset.checkDetail ?? null;

export async function press(target: string | HTMLElement): Promise<void> {
  const element = typeof target === "string" ? find(target) : target;
  element.focus();
  element.click();
  await shown();
}

export async function unfold(open = true): Promise<void> {
  const more = find<HTMLDetailsElement>("[data-check-more]");
  more.open = open;
  more.dispatchEvent(new Event("toggle"));
  await shown();
}

export { KEY };
