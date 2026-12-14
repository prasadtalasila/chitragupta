import { reactive } from "vue";

import type { VersionEntry } from "@/api/generated/draft/dossier/versions";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const AGENT_RUN = "agent-run";

export function whenOf(takenAt: string): string {
  const found = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2})/.exec(takenAt);
  if (!found) return takenAt;
  const [, year, month, date, minute] = found;
  return `${Number(date)} ${MONTHS[Number(month) - 1]} ${year} ${minute}`;
}

export function isAgentRun(entry: VersionEntry): boolean {
  return entry.trigger === AGENT_RUN;
}

export function aboutOf(entry: VersionEntry): string {
  if (entry.phase !== null) return `${entry.phase} · ${entry.skill ?? `webapp turn (${entry.harness ?? "unknown harness"})`}`;
  if (entry.taken_by !== entry.trigger) return "";
  if (entry.label) return entry.label;
  return entry.revision_label ? `“${entry.revision_label}”` : "";
}

export function folderOf(entry: VersionEntry): string {
  return entry.path.split("/").at(-1)!;
}

export function refOf(entry: VersionEntry): string {
  return String(entry.number).padStart(3, "0");
}

export function versionLine(entry: VersionEntry): string {
  return [refOf(entry), whenOf(entry.taken_at), entry.taken_by, aboutOf(entry)].filter(Boolean).join(" · ");
}

// One setting per draft, shared by the Versions table and the version pickers.
const shown = reactive<Record<string, boolean>>({});

export function showsAgentRuns(draft: string): boolean {
  return shown[draft] ?? false;
}

export function setShowsAgentRuns(draft: string, value: boolean): void {
  shown[draft] = value;
}

export function listed(entries: readonly VersionEntry[], draft: string): VersionEntry[] {
  return entries.filter((entry) => showsAgentRuns(draft) || !isAgentRun(entry));
}
