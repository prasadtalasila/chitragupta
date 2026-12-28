import type { LocationQueryRaw, RouteLocationRaw } from "vue-router";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { useLandingStore } from "@/stores/landing";
import { useShellStore } from "@/stores/shell";

export type DraftView = "dossier";

// A bare "-" segment is written %2D, so no key can hold the "/-/" that starts a view.
function encodedKey(key: string): string {
  return key
    .split("/")
    .map((part) => (part === "-" ? "%2D" : encodeURIComponent(part)))
    .join("/");
}

export function draftUrl(key: string, view?: DraftView, item?: string): string {
  const base = `/drafts/${encodedKey(key)}`;
  if (!view) return base;
  return `${base}/-/${view}${item ? `/${encodeURIComponent(item)}` : ""}`;
}

// Where a filed report is read: the agenda in the Report step, the figures' on Figures, every other on Checks. No kind: Checks.
export function reportStep(kind?: string): { step: string; check?: string } {
  if (kind === "agenda") return { step: "report" };
  if (kind === "figure") return { step: "figures" };
  return kind ? { step: "checks", check: kind } : { step: "checks" };
}

export function reportAt(key: string, kind?: string, query: LocationQueryRaw = {}): { path: string; query: LocationQueryRaw } {
  return { path: draftUrl(key), query: { ...reportStep(kind), ...query } };
}

export function keyOf(draftPath: string, entries: readonly DossierEntry[]): string | null {
  return entries.find((entry) => entry.draft === draftPath)?.name ?? null;
}

export function draftOf(key: string, entries: readonly DossierEntry[]): string | null {
  return entries.find((entry) => entry.name === key)?.draft ?? null;
}

export function notADraft(name: string): string {
  return `${name.split("/").pop()} is not a draft: it has no dossier. Start it from a card to create one.`;
}

// Where a draft's path leads: its key's address, or Home with a notice when no dossier names it.
export async function draftLocation(path: string, query: LocationQueryRaw = {}, view?: DraftView): Promise<RouteLocationRaw> {
  const landing = useLandingStore();
  const key = await landing.lookup((entries) => keyOf(path, entries));
  if (key) return { path: draftUrl(key, view), query };
  if (landing.listed === "ready") useShellStore().landingNotice = notADraft(path);
  return { path: "/", query: {} };
}
