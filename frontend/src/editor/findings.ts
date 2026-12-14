import type { DraftSaved } from "@/api/generated/api/draft-saved";
import type { Dismissal, Fix, StylePayload } from "@/api/generated/draft/style";

import { columnSpan, lineStarts } from "./columns";

export type Severity = "error" | "warning" | "info";

export interface Finding {
  line: number;
  message: string;
  severity: Severity;
  source: "gate" | "draft style";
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
      message: `${key.citekey} is not a parsed citekey in the ledger${key.status ? ` (${key.status})` : ""}.`,
      severity: "error" as const,
      source: "gate" as const,
    })),
  );
}

export type Level = "error" | "warning" | "suggestion";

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
  fix?: Fix;
  dismissed?: Dismissal;
}

const LEVELS: Record<string, Level> = { error: "error", warning: "warning" };
const SEVERITIES: Record<Level, Severity> = { error: "error", warning: "warning", suggestion: "info" };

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
          ...(occurrence.fix && { fix: occurrence.fix }),
          ...(occurrence.dismissed && { dismissed: occurrence.dismissed }),
        };
      }),
    ),
  );
}
