import { vi } from "vitest";

import type { Binding } from "@/api/generated/webapp/agent-event";
import DraftSelector from "@/shell/DraftSelector.vue";
import { useAgentStore } from "@/stores/agent";

import { SESSION, settle } from "./agent-dom";
import { mountWithApp } from "./helpers";

export const PASSING = "content/drafts/twin-basics/ch-staleness.md";
export const FAILING = "content/drafts/dt-overview/survey.md";
export const NEW = "content/drafts/fresh/notes.md";
export const PASSING_TITLE = "Staleness in twins";
export const FAILING_TITLE = "A survey of twins";

const LIST = {
  verb: "draft dossier list",
  command: "python -m chitragupta.draft dossier list --json",
  version: "7.7.9",
  dossiers_dir: "content/dossiers",
  relpath: "content/dossiers",
  dossiers: [
    { name: "twin-basics/ch-staleness", draft_missing: false, draft: PASSING, genre: "survey", modified: "2026-12-01T00:00:00Z", folders: ["twin-basics"], title: PASSING_TITLE },
    { name: "dt-overview/survey", draft_missing: false, draft: FAILING, genre: "survey", modified: "2026-12-02T00:00:00Z", folders: ["dt-overview"], title: FAILING_TITLE },
    { name: "gone", draft_missing: true, draft: null, genre: "survey", modified: null, folders: [], title: null },
  ],
  notes: [],
};

type Answer = { status: number; body?: unknown };

export function served(planned: Record<string, Answer[]> = {}) {
  const fetcher = vi.fn(async (path: string) => {
    const answer = planned[path]?.shift() ?? { status: 200, body: path === "/api/draft/dossier/list" ? LIST : { scope: "read" } };
    return { ok: answer.status < 300, status: answer.status, json: () => Promise.resolve(answer.body ?? null) };
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function posted(fetcher: ReturnType<typeof vi.fn>, path: string): unknown[] {
  return fetcher.mock.calls.filter(([at]) => at === path).map(([, init]) => JSON.parse(init.body));
}

export function binding(draft: string, fields: Partial<Binding> = {}): Binding {
  return { draft, new: false, snapshot: "webapp-bind-20261202-101500-ab12", gate: "unchecked", ...fields };
}

export function trigger(): HTMLButtonElement {
  return document.querySelector("button") as HTMLButtonElement;
}

export function labelOf(found: HTMLElement): string {
  return (found.querySelector("[data-part=label]")?.textContent ?? found.textContent ?? "").trim();
}

export function menuItems(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>('[data-slot="popover-content"] button, [data-slot="popover-content"] [role="treeitem"]')];
}

export function item(name: string): HTMLElement {
  return menuItems().find((found) => labelOf(found) === name) as HTMLElement;
}

export function buttonNamed(name: string): HTMLButtonElement {
  return [...document.querySelectorAll("button")].find((found) => found.textContent?.trim() === name) as HTMLButtonElement;
}

export function mountSelector() {
  return mountWithApp(DraftSelector);
}

export async function selector(bound: Binding | null = null, state: Record<string, unknown> = {}) {
  await mountSelector();
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION, scope: bound ? `draft:${bound.draft}` : "read", binding: bound }, ...state });
  await settle();
  return agent;
}

export async function openMenu() {
  trigger().click();
  await settle();
}

export async function openDialog() {
  await openMenu();
  item("Roll back…").click();
  await settle();
  await settle();
}
