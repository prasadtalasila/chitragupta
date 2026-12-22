import type { CitationsNetwork, Field } from "@/api/generated/corpus/citations";

import { citationsAt, click, DATA, serve, settled } from "./citations-fixture";

export const AT = "/corpus/citations/table";

export function at(...filters: string[]): string {
  return `${AT}?${new URLSearchParams(filters.map((each) => ["filter", each]))}`;
}

export function field(name: string, kind: Field["kind"], own: Partial<Field> = {}): Field {
  return { name, label: name.toUpperCase(), kind, known: 11, min: null, max: null, choices: [], ...own };
}

export async function open(url = AT, own: Partial<CitationsNetwork> = {}, width = 1440) {
  const server = serve((ask) => {
    const asked = Boolean(ask.filter?.length || ask.find || ask.sort);
    return Promise.resolve({ ...(asked ? DATA.reviews : DATA.whole), ...own });
  });
  const mounted = await citationsAt(url, width);
  return { ...mounted, server };
}

export function toolbar(): HTMLElement {
  return document.querySelector("[data-citations-toolbar]") as HTMLElement;
}

export function filtersButton(): HTMLButtonElement {
  return toolbar().querySelector("[data-filters]") as HTMLButtonElement;
}

export async function openPanel(): Promise<HTMLElement> {
  await click(filtersButton());
  return panel()!;
}

export function panel(): HTMLElement | null {
  return document.querySelector('[role="dialog"][aria-label="Filters"]');
}

export function controls(): HTMLElement[] {
  return [...panel()!.querySelectorAll<HTMLElement>('[role="group"][data-filter]')];
}

export function labelOf(control: HTMLElement): string {
  return document.getElementById(control.getAttribute("aria-labelledby")!)!.textContent!.trim();
}

export function control(label: string): HTMLElement {
  return controls().find((each) => labelOf(each) === label) as HTMLElement;
}

export function named<T extends HTMLElement = HTMLInputElement>(name: string, root: ParentNode = document): T {
  return root.querySelector(`[aria-label="${name}"]`) as T;
}

export function tick(label: string, value: string): HTMLInputElement {
  const found = [...control(label).querySelectorAll("label")].filter((each) => each.querySelector("[data-value]")!.textContent === value);
  return found.at(-1)?.querySelector("input") as HTMLInputElement;
}

export function type(input: HTMLInputElement, text: string): void {
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

export async function choose(select: HTMLSelectElement, value: string): Promise<void> {
  select.value = value;
  select.dispatchEvent(new Event("change", { bubbles: true }));
  await settled();
}

export async function press(target: HTMLElement, key: string): Promise<void> {
  target.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  await settled();
}

export function chips(): string[] {
  return [...toolbar().querySelectorAll("[data-chip]")].map((chip) => chip.querySelector("[data-chip-text]")!.textContent!);
}

export function status(): HTMLElement {
  return toolbar().querySelector('[role="status"]') as HTMLElement;
}

export function clears(): HTMLButtonElement[] {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].filter((each) => each.textContent!.trim() === "Clear filters");
}
