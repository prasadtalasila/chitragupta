import type { DraftSaved } from "@/api/generated/api/draft-saved";
import type { StylePayload } from "@/api/generated/draft/style";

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

const SEVERITIES: Record<string, Severity> = { error: "error", warning: "warning" };

export function styleFindings(style: StylePayload): Finding[] {
  return style.drafts.flatMap((report) =>
    report.findings.map((found) => ({
      line: found.line,
      message: `${found.rule}: ${found.message}`,
      severity: SEVERITIES[found.severity] ?? "info",
      source: "draft style" as const,
    })),
  );
}
