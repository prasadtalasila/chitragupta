import { vi } from "vitest";

import type { LedgerFound } from "@/api/generated/corpus/ledger";

import { ABSENT, answer, collections, items, ROWS, summary } from "./corpus-data";
import { PAPERS } from "./paper-dom";
import usage from "./usage-data.json";

const ENVELOPE = { verb: "corpus ledger" as const, command: "corpus ledger --json", version: "7.7.9", notes: [] as string[] };

export function found(text: string, extra: Partial<LedgerFound> = {}): LedgerFound {
  const factory = ROWS[2]!;
  return {
    ...ENVELOPE,
    view: "found",
    find: text,
    limit: 5,
    citekeys: [factory],
    authors: [{ name: "C. Chen", papers: 1 }],
    titles: [ROWS[1]!],
    counts: { citekeys: 1, authors: 1, titles: 11 },
    ...extra,
  };
}

export interface Explorer {
  rows?: typeof ROWS;
  absent?: boolean;
  fail?: number | "offline" | "never";
  figures?: unknown;
  tldr?: unknown;
  found?: LedgerFound;
}

// The ledger route as the explorer asks it: rows for a list, groups for quick-find, the summary otherwise.
export function explorerServer(plan: Explorer = {}) {
  const fetcher = vi.fn((path: string) => {
    const query = new URL(path, "http://x").searchParams;
    if (plan.fail === "never") return new Promise(() => undefined);
    if (plan.fail === "offline") return Promise.reject(new TypeError("network"));
    if (plan.fail) return answer({ detail: "boom" }, plan.fail);
    if (path.startsWith("/api/corpus/ledger")) {
      if (plan.absent) return answer(ABSENT);
      if (query.get("grouped") === "true") return answer(plan.found ?? found(query.get("find") as string));
      if (query.get("collections") === "true") return answer(collections());
      if (query.get("list") === "true") return answer({ ...items(query.get("status"), null, plan.rows ?? ROWS), find: query.get("find"), sort: query.get("sort") ?? "citekey" });
      return answer(summary());
    }
    if (path.startsWith("/api/draft/figures")) return answer(plan.figures ?? { ...ENVELOPE, verb: "draft figures", citekey: query.get("citekey"), figures: null, reason: `no figure index for ${query.get("citekey")}`, draft: null, section: null, unmatched: [] });
    if (path.startsWith("/api/draft/tldr/show")) return answer(plan.tldr ?? { verb: "draft tldr show", command: "x", version: "1", notes: [], citekey: query.get("citekey"), summary: "An abstract.", source: "abstract", stale: false });
    if (path.startsWith("/api/draft/dossier/discover")) return answer(usage.paper);
    if (path.startsWith("/api/paper")) return answer(PAPERS[query.get("citekey") as string] ?? { ...PAPERS.sample_dt_overview_2024!, citekey: query.get("citekey") });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function asked(fetcher: { mock: { calls: unknown[][] } }, prefix: string): string[] {
  return fetcher.mock.calls.map((call) => String(call[0])).filter((path) => path.startsWith(prefix));
}
