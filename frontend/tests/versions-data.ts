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
