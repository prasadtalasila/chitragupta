import { vi } from "vitest";

import type { ShowPayload, TokensRow } from "@/api/generated/draft/tokens/show";

import { answer } from "./corpus-data";
import { dossierList } from "./runs-data";

export function tokensRow(key: string, fields: Partial<TokensRow> = {}): TokensRow {
  return {
    key,
    sessions: 1,
    harnesses: 1,
    input: 0,
    output: 0,
    total: 0,
    lower_bound: false,
    irregular: false,
    includes_earlier: false,
    subagents_unknown: false,
    harness: null,
    model: null,
    effort: null,
    skills: [],
    ended: null,
    cost_usd: 0.42,
    ...fields,
  };
}

export function tokensAnswer(fields: Partial<ShowPayload> = {}): ShowPayload {
  return {
    verb: "draft tokens show",
    command: "chitragupta draft tokens show --json",
    version: "9.12.0",
    notes: [],
    by: "draft",
    rows: [],
    unattributed: null,
    summary: tokensRow("all", { sessions: 0, harnesses: 0 }),
    lines: 0,
    skipped_lines: 0,
    log: "content/tokens.jsonl",
    drafts_dir: "content/drafts",
    ...fields,
  };
}

export const SESSIONS = tokensAnswer({
  by: "session",
  rows: [
    tokensRow("s-1", { input: 384016, output: 3000, total: 387016, harness: "claude-code", model: "claude-sonnet-5-5", effort: "high", skills: ["draft-reviser"], ended: "2026-12-11T14:31:07Z" }),
    tokensRow("s-2", { input: 377749, output: 5521, total: 383270, harness: "codex", model: "qwen3.6-35b-a3b", skills: ["draft-reviser"], ended: "2026-12-09T10:02:00Z" }),
    tokensRow("s-3", { input: 2830000, output: 43479, total: 2873479, lower_bound: true, harness: "opencode", model: "qwen3.6-35b-a3b", skills: ["textbook-chapter-writer"], ended: "2026-12-02T16:40:00Z" }),
  ],
  summary: tokensRow("all", { sessions: 3, harnesses: 3, input: 3591765, output: 52000, total: 3643765, lower_bound: true, cost_usd: 12.5 }),
  lines: 9,
});

export const BY_DRAFT = tokensAnswer({
  rows: [
    tokensRow("dt-overview/survey.md", { sessions: 2, harnesses: 2, input: 4500000, output: 34000, total: 4534000 }),
    tokensRow("dt-overview/other.md", { sessions: 3, harnesses: 3, input: 3590000, output: 52000, total: 3642000, lower_bound: true }),
  ],
  unattributed: tokensRow("unattributed", { sessions: 2, input: 1210000, output: 9000, total: 1219000 }),
  summary: tokensRow("all", { sessions: 7, harnesses: 3, input: 9300000, output: 95000, total: 9396000, lower_bound: true, cost_usd: 31.25 }),
  lines: 41,
});

export const BY_SKILL = tokensAnswer({
  by: "skill",
  rows: [tokensRow("draft-reviser", { sessions: 4, input: 5000000, output: 40000, total: 5040000 })],
  summary: tokensRow("all", { sessions: 4, input: 5000000, output: 40000, total: 5040000 }),
  lines: 41,
});

export function tokensServer(answers: Record<string, unknown> = {}) {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/draft/dossier/list")) return answer(dossierList(["dt-overview/survey", "archive/dt-overview/other"]));
    if (!path.startsWith("/api/draft/tokens/show")) return new Promise(() => undefined);
    const query = new URL(path, "http://x").searchParams;
    const by = query.get("by") ?? "draft";
    return answer(answers[`${by}|${query.get("draft") ?? ""}`] ?? answers[by] ?? tokensAnswer({ by }));
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function tokensAsked(fetcher: { mock: { calls: unknown[][] } }): string[] {
  return fetcher.mock.calls.map((call) => String(call[0])).filter((path) => path.startsWith("/api/draft/tokens/show"));
}
