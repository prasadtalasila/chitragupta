import { vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";

import { BOOK, type BookPlan, nextOf, pipeline, tablePipeline, withNext } from "./book-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { bookServer } from "./book-data";

const LINES = {
  assembled: nextOf("current", "nothing is waiting.", null),
  stale: nextOf("out-of-date", "assemble again; the built book is out of date.", "assemble", { reasons: ["A chapter or its acceptance changed after the book was built."] }),
  blocked: nextOf("out-of-date", "assemble again; the built book is out of date.", "assemble", { reasons: ["The outline changed.", "Not in the built book: Drift."] }),
  ready: nextOf("assemble", "assemble the book; there is nothing to read yet.", "assemble"),
};

export function builtPipeline(state: "assembled" | "stale" | "blocked" | "ready" = "assembled", only?: readonly string[]) {
  const base = tablePipeline(only);
  const stops = base.stops.map((stop) => (stop.id === "assemble" ? { ...stop, state, detail: "d" } : stop));
  return withNext(pipeline({ ...base, stops, current: state === "assembled" ? "signoff_2" : "assemble" }), "signoff_2", LINES[state]);
}

export async function readAt(observer: ReturnType<typeof stubResizeObserver>, plan: BookPlan = {}, query = "?stop=read", width = 1440) {
  plan.pipeline ??= builtPipeline();
  const fetcher = bookServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

export function read(): HTMLElement {
  return document.querySelector("[data-read]") as HTMLElement;
}

export function shownChoice(): HTMLSelectElement {
  return document.querySelector("[data-show]") as HTMLSelectElement;
}

export function formatButton(format: string): HTMLButtonElement {
  return document.querySelector(`[data-format="${format}"]`) as HTMLButtonElement;
}

export async function choose(id: string): Promise<void> {
  shownChoice().value = id;
  shownChoice().dispatchEvent(new Event("change"));
  await settle();
}

export function line(): HTMLElement | null {
  return read().querySelector("[data-next]");
}
