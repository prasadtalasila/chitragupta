import AppShell from "@/shell/AppShell.vue";

import { vi } from "vitest";

import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { stepsServer, type StepsPlan } from "./steps-data";

export async function stepsAt(observer: ReturnType<typeof stubResizeObserver>, width = 1440, plan: StepsPlan = {}, query = "") {
  const fetcher = stepsServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/drafts/dt-overview/survey${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await vi.dynamicImportSettled();
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, fetcher };
}

export function menu(root: ParentNode = document): string[] {
  return [...root.querySelectorAll('nav[aria-label="Draft steps"] [data-group]')].map((group) =>
    [group.querySelector("h3")!.textContent, ...[...group.querySelectorAll("[data-step-id]")].map((found) => found.textContent!.replace(/\s+/g, " ").trim())].join(": "),
  );
}

export function stepButton(id: string): HTMLButtonElement {
  return document.querySelector<HTMLButtonElement>(`nav[aria-label="Draft steps"] [data-step-id="${id}"]`)!;
}

export function calls(fetcher: { mock: { calls: unknown[][] } }, part: string): number {
  return fetcher.mock.calls.filter(([path]) => String(path).includes(part)).length;
}
