import { vi } from "vitest";

import { getPoints } from "@/api/skeleton";
import { usePointsStore } from "@/stores/points";

import { answer } from "./corpus-data";
import { settle } from "./landing-dom";
import { DRAFT, LOOP, points, SYNC } from "./skeleton-data";
import { opened, view } from "./sources-dom";

export const card = (kind: string) => document.querySelector<HTMLElement>(`[data-skeleton-card][data-kind="${kind}"]`)!;
export const doc = () => view().state.doc.toString();
export const problem = () => document.querySelector("[data-skeleton-problem]")?.textContent;
const DROP = "/api/draft/dossier/drop-pick/apply";
export const CONFIRM = { title: "Drop this pick?", text: "t", details: [`- \`${SYNC}\`, p. 1: ${LOOP}`], choices: null, expect: "e".repeat(64), snapshot: false, action: null, blocked: false };
export const dropped = (fields: object = {}) => ({
  payload: { verb: "draft dossier drop-pick", command: "c", version: "1", draft: DRAFT, outline: "o", heading: "How old", citekey: SYNC, digest: "0123456789ab", entry: "- x", label: false, applied: true, prunable: false, notes: [], ...fields },
  snapshot: null,
  gate: null,
});

export function serveDrop(confirm: () => Promise<unknown>, write: () => Promise<unknown> = () => answer(dropped())) {
  const before = vi.mocked(fetch);
  vi.stubGlobal("fetch", vi.fn((path: string, init?: RequestInit) => (path === "/api/confirm" ? confirm() : path === DROP ? write() : before(path, init))));
}

export async function shown(fields: Parameters<typeof points>[0] = {}, draft = DRAFT) {
  vi.mocked(getPoints).mockResolvedValue(points({ draft, ...fields }));
  const mounted = await opened({ draft, skeleton: true });
  await usePointsStore().refresh(draft);
  await settle();
  return mounted;
}
