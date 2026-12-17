import { vi } from "vitest";
import { h, ref } from "vue";

import CarryDialog from "@/carry/CarryDialog.vue";
import type { Picked } from "@/carry/where";

import { settle } from "./agent-dom";
import { ONE, SURVEY } from "./carry-data";
import { mountWithApp } from "./helpers";

export const PLAN = "/api/draft/carry/plan";
export const APPLY = "/api/draft/carry/apply";
const SECTION: Picked = { kind: "section", value: ONE };
export const CLASH = { choice: "figure clash", subject: "figures/sync-loop", taken: "rename", default: true, flag: "--on-clash", others: ["reuse", "omit"] };
export const CITED = { choice: "cited outside the selection", subject: "table strategies", taken: "bring", default: true, flag: "--on-ref", others: ["cut", "leave"] };


export async function dialog(props: { picked?: Picked; move?: boolean; moveBlocked?: string | null } = {}) {
  const open = ref(true);
  const done = vi.fn();
  const { router } = await mountWithApp({
    setup: () => () => h(CarryDialog, { source: SURVEY, picked: SECTION, move: false, moveBlocked: null, ...props, open: open.value, "onUpdate:open": (next: boolean) => (open.value = next), onDone: done }),
  });
  await settle();
  return { open, done, router };
}

export function find(selector: string): HTMLElement {
  return document.querySelector<HTMLElement>(`[data-carry-dialog] ${selector}`)!;
}

export function text(selector = ""): string {
  return (selector ? find(selector) : document.querySelector("[data-carry-dialog]")!).textContent!.replace(/\s+/g, " ").trim();
}

export function input(selector: string): HTMLInputElement {
  return find(selector) as HTMLInputElement;
}

export function button(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("[data-carry-dialog] button")].find((found) => found.textContent!.trim() === name)!;
}

export async function choose(selector: string): Promise<void> {
  input(selector).click();
  await settle();
}

export async function press(name: string): Promise<void> {
  button(name).click();
  await settle();
}
