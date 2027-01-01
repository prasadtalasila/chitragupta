import type { LivePayload } from "@/api/generated/api/draft-style-live";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import type { Dismissal, Occurrence, StylePayload } from "@/api/generated/draft/style";

import { columnSpan, lineStarts } from "./columns";
import type { ClaimSpan } from "./tracked";

export type Severity = "error" | "warning" | "info";

export interface Finding {
  line: number;
  message: string;
  severity: Severity;
  source: "citations" | "draft style";
}

export type Mode = "markdown" | "latex";

// Chosen by the draft's suffix: a `.tex` fragment is LaTeX, anything else Markdown.
export function modeOf(draft: string): Mode {
  return draft.endsWith(".tex") ? "latex" : "markdown";
}

// The gate's unknown citekeys, at the lines the core named; the page adds and rewrites no key.
export function gateFindings(saved: DraftSaved): Finding[] {
  return saved.gate.files.flatMap((file) =>
    file.unknown.map((key) => ({
      line: key.line,
      message: `${key.citekey} is not a parsed paper in your corpus${key.status ? ` (${key.status})` : ""}.`,
      severity: "error" as const,
      source: "citations" as const,
    })),
  );
}

export type Level = "error" | "warning" | "suggestion";

export const SPELLING = "chitragupta.Spelling";

// One of a fix's edits, as the core built it: `text` replaces the finding's span widened by `lead` before it and
// `trail` after it, so the edit holds only while the text around the span still reads so.
export interface Choice {
  label: string;
  text: string;
  lead: string;
  trail: string;
  // The rule's own word, before `text` took the match's capital; "" for a removal.
  replacement: string;
}

// One occurrence of a draft style finding: `from` and `to` are its span in the text the style run read, absent for
// a finding that marks a whole line.
export interface StyleFinding extends Finding {
  source: "draft style";
  id: string;
  rule: string;
  match: string;
  level: Level;
  from?: number;
  to?: number;
  choices?: Choice[];
  // The sentence it is in; none for a finding about the whole draft.
  sentence?: ClaimSpan;
  dismissed?: Dismissal;
  // From a typing run, so current with the text in the editor and never "edited".
  live?: boolean;
}

const LEVELS: Record<string, Level> = { error: "error", warning: "warning" };
const SEVERITIES: Record<Level, Severity> = { error: "error", warning: "warning", suggestion: "info" };

function choicesOf(occurrence: Occurrence, text: string, starts: readonly number[], from: number, to: number): Choice[] {
  return occurrence.fix!.edits.map((edit, at) => {
    const range = columnSpan(text, starts, edit.line, edit.column, edit.end_column)!;
    return { label: edit.label, text: edit.text, lead: text.slice(range.from, from), trail: text.slice(to, range.to), replacement: occurrence.fix!.replacements?.[at] ?? "" };
  });
}

export function styleFindings(style: StylePayload, text: string): StyleFinding[] {
  const starts = lineStarts(text);
  return style.drafts.flatMap((report) =>
    report.findings.flatMap((group) =>
      group.occurrences.map((occurrence) => {
        const level = LEVELS[group.severity] ?? "suggestion";
        const { line, column, end_column: end } = occurrence;
        const span = column && end ? columnSpan(text, starts, line, column, end) : null;
        return {
          line,
          message: group.message,
          severity: SEVERITIES[level],
          source: "draft style" as const,
          id: occurrence.id,
          rule: group.rule,
          match: group.match,
          level,
          ...span,
          ...(occurrence.fix && span && { choices: choicesOf(occurrence, text, starts, span.from, span.to) }),
          ...(occurrence.sentence && { sentence: occurrence.sentence }),
          ...(occurrence.dismissed && { dismissed: occurrence.dismissed }),
        };
      }),
    ),
  );
}

export function liveFindings(payload: LivePayload, text: string): StyleFinding[] {
  const starts = lineStarts(text);
  return payload.findings.map((found) => {
    const level = LEVELS[found.severity] ?? "suggestion";
    const { line = 0, column, end_column: end } = found;
    const span = column && end ? columnSpan(text, starts, line, column, end) : null;
    return { id: found.id, rule: found.rule, match: found.match, message: found.message, line, level, severity: SEVERITIES[level], source: "draft style" as const, live: true, ...span };
  });
}
