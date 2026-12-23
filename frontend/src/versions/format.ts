import type { VersionEntry } from "@/api/generated/draft/dossier/versions";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function dayOf(text: string): string {
  const found = /^(\d{4})-(0[1-9]|1[0-2])-(\d{2})/.exec(text);
  return found ? `${Number(found[3])} ${MONTHS[Number(found[2]) - 1]} ${found[1]}` : text;
}

export function whenOf(takenAt: string): string {
  const found = /^\d{4}-\d{2}-\d{2}T(\d{2}:\d{2})/.exec(takenAt);
  return found ? `${dayOf(takenAt)} ${found[1]}` : takenAt;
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
