import { vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";

import { assembly, BOOK, bookServer, type BookPlan, nextOf, pipeline, show } from "./book-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";

const SIGNED = { ...pipeline().spec!, state: "signed" as const, recorded: "abc123def456", chapters: null };

export function readyPipeline(fields: Parameters<typeof pipeline>[0] = {}) {
  const base = pipeline();
  const chapters = base.units!.chapters.map((row) => ({ ...row, state: "accepted" as const }));
  const stops = base.stops.map((stop) => (stop.id === "assemble" ? { ...stop, state: "ready" as const, detail: "No content/rendered/twin-basics/book.tex yet.", next: nextOf("assemble", "assemble the book.", "assemble") } : stop));
  return pipeline({ spec: SIGNED, units: { ...base.units!, chapters, accepted: 2 }, stops, ...fields });
}

export async function assembleAt(observer: ReturnType<typeof stubResizeObserver>, plan: BookPlan = {}, width = 1440) {
  plan.show ??= show({ author: "A. Author" });
  const fetcher = bookServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}?stop=assemble`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

export function dialog(): HTMLElement {
  return document.querySelector("[data-assemble-dialog]") as HTMLElement;
}

export function field(name: string): HTMLInputElement {
  return dialog().querySelector(`input[name="${name}"]`) as HTMLInputElement;
}

export async function typeInto(input: HTMLInputElement, value: string): Promise<void> {
  input.value = value;
  input.dispatchEvent(new Event("input"));
  await settle();
}

export function posted(fetcher: Awaited<ReturnType<typeof assembleAt>>["fetcher"]) {
  const found = fetcher.mock.calls.filter(([path]) => path === "/api/draft/book/assemble") as unknown as [string, RequestInit][];
  return found.map(([, init]) => JSON.parse(String(init.body)));
}

export const RUNNING = assembly({ state: "running", ended: null }, { units: "ok", registry: "warn", back_matter: "ok", fragments: "ok", compose: "running" });

export function line(): HTMLElement | null {
  return document.querySelector("[data-next]");
}
