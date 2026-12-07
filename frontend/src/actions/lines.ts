import type { GatePayload } from "@/api/generated/draft/gate";

export interface Result {
  title: string;
  lines: readonly string[];
  problem: string | null;
}

export interface Shown {
  lines: readonly string[];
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
