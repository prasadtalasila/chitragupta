import type { GateEvent, GateFile, RollbackEvent } from "@/api/generated/webapp/agent-event";

function failedLines(file: GateFile): string[] {
  const keys = file.unknown.map((key) => `- ${file.path}, line ${key.line}: ${key.citekey}${key.status ? ` (${key.status})` : ""}`);
  return file.outside ? [...keys, `- ${file.path}: ${file.outside}`] : keys;
}

// The gate's own report, for the person to send: never a key to use instead.
export function gateReport(gate: GateEvent): string {
  const lines = gate.files.filter((file) => !file.ok).flatMap(failedLines);
  const problem = gate.problem ? [gate.problem] : [];
  return [
    `The citation gate failed on ${gate.draft}:`,
    ...problem,
    ...lines,
    "Use only a citekey that python -m chitragupta.draft retrieve search returns, or take out the claim.",
    "",
  ].join("\n");
}

export function rollbackNote(rollback: RollbackEvent): string {
  const left = rollback.left.length ? [`Files made since then are left as they are: ${rollback.left.join(", ")}.`] : [];
  return [
    `I rolled ${rollback.draft} back to ${rollback.restored_from}, the snapshot taken when I let you write it.`,
    `What it replaced is saved as ${rollback.saved_as}.`,
    ...left,
    "Read the draft again before you change it.",
    "",
  ].join("\n");
}
