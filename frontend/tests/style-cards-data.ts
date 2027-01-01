export const DRAFT = "content/drafts/dt-overview/survey.md";
export const TEXT = "# T\n😀 Obviously the twin is comprised of parts.\nWe utilize it.\n";
export const ENVELOPE = { command: "c", version: "1", notes: [] };
export const CONFIRMED = { title: "Dismiss?", text: "t", details: [], choices: null, expect: "e".repeat(64), snapshot: false, action: null, blocked: false };
export const ROW = { rule: "Microsoft.Wordiness", match: "utilize", sentence: "we utilize it.", reason: "house usage", date: "2026-12-14", by: "person" };
export const GATE = { ...ENVELOPE, verb: "draft gate", problem: null, files: [{ path: DRAFT, ok: true, citations: 0, unknown: [], outside: null, said: "The draft cites nothing yet." }] };

function edit(label: string, line: number, column: number, end_column: number, text: string) {
  return { label, line, column, end_column, text };
}

function group(rule: string, match: string, severity: string, occurrences: object[]) {
  return { rule, match, line: 1, message: `${rule.split(".").pop()} says.`, severity, count: occurrences.length, dismissed: 0, id: rule.slice(0, 7), occurrences };
}

const on = (line: number, from_col: number, to_col: number) => ({ sentence: { from_line: line, from_col, to_line: line, to_col } });
const OBVIOUSLY = on(2, 0, 43);
const UTILIZE = on(3, 0, 14);

const FINDINGS = [
  group("chitragupta.DefectMarkers", "Obviously", "warning", [{ id: "d.0001", line: 2, ...OBVIOUSLY, column: 3, end_column: 11, fix: { kind: "remove", edits: [edit("Delete “Obviously”", 2, 3, 13, "T")] } }]),
  group("chitragupta.ComprisedOf", "is comprised of", "warning", [{ id: "c.0001", line: 2, ...OBVIOUSLY, column: 22, end_column: 36, fix: { kind: "replace", replacements: ["comprises"], edits: [edit("Replace with “comprises”", 2, 22, 36, "comprises")] } }]),
  group("Microsoft.Wordiness", "utilize", "suggestion", [{ id: "w.0001", line: 3, ...UTILIZE, column: 4, end_column: 10, fix: { kind: "replace", replacements: ["use", "employ"], edits: [edit("Replace with “use”", 3, 4, 10, "use"), edit("Replace with “employ”", 3, 4, 10, "employ")] } }]),
  group("Vale.Spelling", "twin", "error", [{ id: "s.0001", line: 2, ...OBVIOUSLY, column: 17, end_column: 20 }]),
  group("house.Profile", "T", "suggestion", [{ id: "p.0001", line: 1, ...on(1, 0, 3), dismissed: { reason: null, date: "2026-12-01" } }]),
  group("house.Lapsed", "", "suggestion", [{ id: "z.0001", line: 0, dismissed: { reason: "elsewhere", date: "2026-12-01" } }]),
];

export function style(findings: object[] = FINDINGS) {
  const report = { draft: DRAFT, language: "en-GB", language_source: "scope.md", proposed_language: null, vale_error: null, spelling_error: null, profile_warnings: [], lapsed: [], silenced: 0, findings };
  return { ...ENVELOPE, verb: "draft style", notice: "n", view: "live", warnings: [], drafts: [report] };
}
