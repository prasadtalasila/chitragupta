import { flushPromises } from "@vue/test-utils";
import { vi } from "vitest";
import { nextTick } from "vue";

import * as citationsApi from "@/api/citations";
import * as client from "@/api/client";
import type { CitationsAbsent, CitationsNetwork, CitationsPaper, Paper } from "@/api/generated/corpus/citations";
import { corpusView, entryOf } from "@/corpus/views";
import AppShell from "@/shell/AppShell.vue";
import { useShellStore } from "@/stores/shell";
import { useCitationsStore } from "@/stores/citations";

import data from "./citations-data.json"; // written by tests/fixtures/citations/make_web_data.py
import { mountWithApp, stubResizeObserver } from "./helpers";

type Ask = Parameters<typeof citationsApi.getCitations>[0];

export const DATA = data as unknown as {
  absent: CitationsAbsent;
  whole: CitationsNetwork;
  reviews: CitationsNetwork;
  none: CitationsNetwork;
  yearDesc: CitationsNetwork;
  around: Record<"one" | "two" | "reviews" | "none" | "alone" | "gone", CitationsNetwork>;
  paper: Record<string, CitationsPaper>;
};

export const HOLM = "W1000000001";
export const OVERVIEW = "sample_dt_overview_2024";
export const ANOMALY = "sample_ml_anomaly_2023";
export const REVIEWS = "work_type:review";
export const POSTERS = "work_type:poster";

export function refusal(code: string, message: string): client.Refusal {
  return new client.Refusal(code, message, { reason: code, message } as never);
}

function aroundFor(chosen: readonly string[], filters: readonly string[]): CitationsNetwork {
  if (chosen.includes("gone")) return DATA.around.gone;
  if (chosen.includes(ANOMALY)) return DATA.around.alone;
  if (filters.includes(POSTERS)) return DATA.around.none;
  if (filters.length) return DATA.around.reviews;
  return chosen.length > 1 ? DATA.around.two : DATA.around.one;
}

export function answerFor(ask: Ask): CitationsNetwork {
  if (ask.around) return aroundFor(ask.around as readonly string[], (ask.filter as readonly string[] | undefined) ?? []);
  if (ask.sort) return { ...DATA.yearDesc, sort: ask.sort as string, desc: ask.desc === "true" };
  const filters = ask.filter as readonly string[] | undefined;
  if (filters?.includes(POSTERS)) return DATA.none;
  return filters?.length || ask.find ? DATA.reviews : DATA.whole;
}

export function serve(answer: (ask: Ask) => Promise<CitationsAbsent | CitationsNetwork> = (ask) => Promise.resolve({ ...answerFor(ask) })) {
  const network = vi.spyOn(citationsApi, "getCitations").mockImplementation(answer);
  const paper = vi.spyOn(citationsApi, "getCitationsPaper").mockImplementation((id) =>
    DATA.paper[id] ? Promise.resolve(DATA.paper[id]) : Promise.reject(refusal("not_found", `${id} is not in the citation network.`)),
  );
  return { network, paper, asks: () => network.mock.calls.map(([ask]) => ask) };
}

export function withPaper(values: Paper["values"], fields: { name: string; kind?: "range" | "boolean" | "choice" | "text" }[] = [], own: Partial<Paper> = {}): CitationsPaper {
  const holm = DATA.paper[HOLM]!;
  const extra = fields.map(({ name, kind = "text" }) => ({ name, label: name.toUpperCase(), kind, known: 1, min: null, max: null, choices: [] }));
  return { ...holm, paper: { ...holm.paper, ...own, values: { ...holm.paper.values, ...values } }, fields: [...holm.fields, ...extra] };
}

let observer: ReturnType<typeof stubResizeObserver>;

export function prepare(): void {
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "9.30.0", min_passage_chars: 0 });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1200, height: 600, top: 0, bottom: 600 } as DOMRect);
}

export async function settled(): Promise<void> {
  for (let round = 0; round < 3; round += 1) {
    await flushPromises();
    await vi.dynamicImportSettled();
    await nextTick();
  }
}

export function resize(width: number): void {
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
}

export function resizeTo(element: Element): void {
  observer.resize(element, 0);
}

export async function citationsAt(at = "/corpus/citations/table", width = 1440) {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await settled();
  return { ...mounted, citations: useCitationsStore() };
}

export function view(): HTMLElement {
  return document.querySelector("[data-citations-view]") as HTMLElement;
}

export function details(): HTMLElement {
  return document.querySelector("[data-citation-details]") as HTMLElement;
}

export function rows(): string[] {
  return [...document.querySelectorAll("[data-citation-row]")].map((row) => row.getAttribute("data-id") as string);
}

export function row(id: string): HTMLElement {
  return document.querySelector(`[data-citation-row][data-id="${id}"]`) as HTMLElement;
}

export function headers(): string[] {
  return [...document.querySelectorAll("[data-citation-table] th button")].map((found) => found.textContent!.replace(/[↑↓]/, "").trim());
}

export function cell(id: string, header: string): HTMLElement {
  return row(id).querySelectorAll("td")[headers().indexOf(header)] as HTMLElement;
}

export function button(name: string, root: ParentNode = document): HTMLButtonElement {
  return [...root.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name) as HTMLButtonElement;
}

export async function click(target: HTMLElement): Promise<void> {
  target.click();
  await settled();
}

export async function goTo(id: string): Promise<void> {
  const entry = entryOf(corpusView(id)).id;
  if (entry === "citations" && document.querySelector("[data-citations-view]")) return click(document.querySelector(`[data-view-bar] [data-view-id="${id}"]`) as HTMLElement);
  useShellStore().lastView[entry] = id;
  await nextTick();
  await click(document.querySelector(`[data-corpus-menu] [data-view-id="${entry}"]`) as HTMLElement);
}
