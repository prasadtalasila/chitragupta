import type { DossierOutlinePayload } from "@/api/generated/draft/dossier/outline";
import type { GatePayload } from "@/api/generated/draft/gate";
import type { SynthesisPayload } from "@/api/generated/review/synthesis";

export interface Result {
  title: string;
  lines: readonly string[];
  problem: string | null;
  // The files a write produced, each downloadable through the token.
  files?: readonly string[];
}

export interface Shown {
  lines: readonly string[];
  files: readonly string[];
}

// Each read's payload as lines for its sheet, in the payload's own order and words.
export function gateLines(payload: GatePayload): string[] {
  const lines = payload.problem ? [payload.problem] : [];
  for (const file of payload.files) {
    lines.push(file.ok ? `${file.path}: OK, ${file.citations} citations.` : `${file.path}: FAIL.`);
    for (const key of file.unknown) lines.push(`Line ${key.line}: ${key.citekey}${key.status ? ` (${key.status})` : ""}`);
  }
  return lines;
}

export function outlineLines(payload: DossierOutlinePayload): string[] {
  if (payload.problems.length) return payload.problems.map((found) => `${found.heading}: ${found.problem}`);
  return [`${payload.outline}: OK, ${payload.sections.length} sections.`];
}

export function synthesisLines(payload: SynthesisPayload): string[] {
  const counts = `${payload.units_total} units (${payload.unit}): ${payload.uncited} uncited, ${payload.single_source} on one source, ${payload.multi_source} on several.`;
  return [counts, ...payload.findings.map((found) => `Line ${found.line}: ${found.kind}`)];
}
