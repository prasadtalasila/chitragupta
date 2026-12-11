import { vi } from "vitest";

import type { DossierDiscoverPayload, PaperRow } from "@/api/generated/draft/dossier/discover";
import * as usageApi from "@/api/usage";

import data from "./usage-data.json";

await Promise.all(["UsageResults", "PaperLayout", "DraftLayout", "ContestedLayout", "TopicLayout", "FindLayout"].map((name) => import(`@/usage/${name}.vue`)));

type Views = "paper" | "draft" | "contested" | "topics" | "topic" | "blank1" | "find" | "interop" | "empty";

export const ANSWERS = data as unknown as Record<Views, DossierDiscoverPayload>;
export const SYNC = "sample_dt_sync_2023";
export const INTEROP = "sample_std_interop_2021";
export const SURVEY = "dt-overview/survey";

type Answer<R> = Omit<DossierDiscoverPayload, "rows"> & { rows: R[] };

export function answer<R = PaperRow>(view: Views, change: (payload: Answer<R>) => void = () => undefined): DossierDiscoverPayload {
  const copy = structuredClone(ANSWERS[view]);
  change(copy as unknown as Answer<R>);
  return copy;
}

export function serveAnswers(...answers: (DossierDiscoverPayload | Error)[]) {
  const spy = vi.spyOn(usageApi, "getAnswer");
  for (const next of answers) spy.mockImplementationOnce(() => (next instanceof Error ? Promise.reject(next) : Promise.resolve(next)));
  return spy;
}

export function texts(selector: string): string[] {
  return [...document.querySelectorAll(selector)].map((found) => found.textContent?.replace(/\s+/g, " ").trim() ?? "");
}

export function hrefOf(found: Element): string {
  return decodeURIComponent(found.getAttribute("href")!.replace(/^#/, ""));
}

export function hrefs(selector: string): string[] {
  return [...document.querySelectorAll(selector)].map(hrefOf);
}

export function link(label: string, within: ParentNode = document): HTMLAnchorElement {
  return [...within.querySelectorAll<HTMLAnchorElement>("a")].find((found) => found.textContent?.trim() === label) as HTMLAnchorElement;
}
