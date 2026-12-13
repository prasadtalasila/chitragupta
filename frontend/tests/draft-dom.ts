import { vi } from "vitest";

import type { Binding } from "@/api/generated/webapp/agent-event";
import { useAgentStore } from "@/stores/agent";
import DraftToolbar from "@/workspace/DraftToolbar.vue";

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
    { name: "twin-basics/ch-staleness", draft_missing: false, draft: PASSING, genre: "survey", modified: "2026-12-01T00:00:00Z", folders: ["twin-basics"], title: PASSING_TITLE, style: null },
    { name: "dt-overview/survey", draft_missing: false, draft: FAILING, genre: "survey", modified: "2026-12-02T00:00:00Z", folders: ["dt-overview"], title: FAILING_TITLE, style: null },
    { name: "gone", draft_missing: true, draft: null, genre: "survey", modified: null, folders: [], title: null, style: null },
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
  return document.querySelector("[data-agent-menu]") as HTMLButtonElement;
}

export function buttonNamed(name: string): HTMLButtonElement {
  return [...document.querySelectorAll("button")].find((found) => found.textContent?.trim() === name) as HTMLButtonElement;
}

export async function selector(bound: Binding | null = null, state: Record<string, unknown> = {}, draft = bound?.draft ?? PASSING) {
  await mountWithApp(DraftToolbar, { draft, mode: "read", fits: true, entry: null });
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION, scope: bound ? `draft:${bound.draft}` : "read", binding: bound }, ...state });
  await settle();
  return agent;
}

export async function openDialog() {
  trigger().click();
  await settle();
  buttonNamed("Roll back…").click();
  await settle();
  await settle();
}
