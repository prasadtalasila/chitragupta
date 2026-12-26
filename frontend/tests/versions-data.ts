import type { VersionEntry } from "@/api/generated/draft/dossier/versions";

export function versionEntry(number: number, fields: Partial<VersionEntry> = {}): VersionEntry {
  const name = String(number).padStart(3, "0") + (fields.label ? `-${fields.label.replace(/\W+/g, "-")}` : "");
  return {
    number,
    label: "",
    taken_at: "2026-12-14T10:05:00",
    trigger: "manual",
    revision_label: "",
    fingerprint: "f",
    draft_name: "survey.md",
    path: `dossiers/survey/versions/${name}`,
    has_dossier: true,
    taken_by: fields.trigger ?? "manual",
    phase: null,
    skill: null,
    harness: null,
    session: null,
    ...fields,
  };
}

export function agentRun(number: number, phase: "start" | "end", skill: string | null): VersionEntry {
  return versionEntry(number, { trigger: "agent-run", taken_by: "agent-run", phase, skill, harness: "claude-code", session: "s1" });
}

export const HISTORY = [
  versionEntry(1, { trigger: "mark-revision", taken_by: "mark-revision", revision_label: "re-ground", taken_at: "2026-12-10T12:38:26" }),
  agentRun(2, "end", "draft-reviser"),
  versionEntry(3, { label: "webapp-bind-20261214-095800-a3f1", taken_by: "webapp-bind", taken_at: "2026-12-14T09:58:00" }),
  agentRun(4, "end", null),
  versionEntry(5, { label: "sent to supervisor", taken_at: "2026-12-14T11:02:09" }),
  versionEntry(6, { label: "plain", has_dossier: false }),
];

export function versions(entries = HISTORY) {
  return { verb: "draft dossier versions", command: "c", version: "9", dossier_versions: entries, notes: [] };
}

export function rows(): string[][] {
  return [...document.querySelectorAll("[data-version]")].map((row) => [...row.querySelectorAll("td")].map((cell) => cell.textContent!.replace(/\s+/g, " ").trim()));
}
