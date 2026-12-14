import { expect, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { collections, items, OVERVIEW, ROWS, summary, SYNC } from "./corpus-data";
import { dossierEntry, mountWithApp, stubResizeObserver } from "./helpers";
import { LIST, landingServer } from "./landing-data";
import { button, choose, settle } from "./landing-dom";

export let observer: ReturnType<typeof stubResizeObserver>;

export function watching(found: ReturnType<typeof stubResizeObserver>): void {
  observer = found;
}

export const WITH_NEW = { ...LIST, dossiers: [...LIST.dossiers, dossierEntry("twin", { draft: "content/drafts/twin.md" })] };

export function ledgerAt(path: string): unknown {
  const url = new URL(path, "http://x");
  if (!url.search) return summary();
  if (url.searchParams.get("collections")) return collections();
  if (url.searchParams.get("collection") === "twins.operations") return items("parsed", "twins.operations", ROWS.filter((row) => row.citekey === SYNC));
  if (url.searchParams.get("collection")) return items("parsed", url.searchParams.get("collection"));
  return items(null, null, url.searchParams.get("find") === "anomaly" ? ROWS : ROWS.filter((row) => row.citekey === OVERVIEW));
}

export async function dialog(plan: Parameters<typeof landingServer>[0] = {}, genre = "survey") {
  const fetcher = landingServer({ list: WITH_NEW, ledgerAt, ...plan });
  const mounted = await mountWithApp(AppShell, {}, "/");
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  await settle();
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION } as never, problem: null });
  (document.querySelector(`[data-genre="${genre}"]`) as HTMLButtonElement).click();
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, fetcher, agent };
}

export function field(label: string): HTMLInputElement | HTMLTextAreaElement {
  const found = [...document.querySelectorAll("label")].find((element) => element.textContent?.trim().startsWith(label));
  return found!.querySelector("input, textarea") as HTMLInputElement;
}

export function labelled(name: string): HTMLInputElement {
  return document.querySelector(`[aria-label="${name}"]`) as HTMLInputElement;
}

export function type(box: HTMLInputElement | HTMLTextAreaElement, value: string): void {
  box.value = value;
  box.dispatchEvent(new Event("input"));
}

export async function say(label: string, value: string) {
  type(field(label), value);
  await settle();
}

export async function tick(label: string) {
  field(label).click();
  await settle();
}

export function reasons(): string[] {
  return [...document.querySelectorAll("#new-draft-reasons li")].map((item) => item.textContent!);
}

export function alert(): string {
  return document.getElementById("new-draft-problem")!.textContent!;
}

export function sentTo(fetcher: ReturnType<typeof landingServer>, path: string): Record<string, unknown>[] {
  return (fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init.body)));
}

export async function confirmedGo() {
  const go = () => document.querySelector("[data-confirm-go]") as HTMLButtonElement | null;
  await vi.waitFor(() => expect(go()?.disabled).toBe(false), { timeout: 2000 });
  go()!.click();
  await settle();
}

export async function create() {
  button("Create draft").click();
  await settle();
  await confirmedGo();
  await vi.waitFor(() => expect(document.querySelector("[data-confirm-go]")).toBeNull());
  await settle();
}

export async function advanced(step?: string) {
  await choose("Advanced");
  if (step) await choose(step);
}

export const INIT = "/api/draft/dossier/init/draft";
