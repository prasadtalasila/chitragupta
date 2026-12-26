import { type InjectionKey, reactive, toRefs, watch } from "vue";

import { getCandidates, rejectCandidate, runCoverage, unrejectCandidate } from "@/api/coverage";
import type { CandidatesPayload, CoverageCard, CoverageRow, RejectedRow } from "@/api/generated/review/candidates";
import { writeProblem } from "@/api/problems";
import type { CardRow } from "@/cards/types";

export interface CoverageSource {
  draft: string;
  saves: number;
  reads: number;
  enabled: boolean;
}

export type CoverageKind = "judge" | "rejected" | "done";

export interface CoverageCardRow extends CardRow {
  card: CoverageCard;
  kind: CoverageKind;
  candidate: CoverageRow | null;
  rejection: RejectedRow | null;
}

export interface Seeing {
  card: CoverageCard;
  row: CoverageRow;
  reasoning: boolean;
  by: symbol;
}

// How long Rejected · Undo · Add reason stays.
export const SHOWN = 8000;

export const where = (card: CoverageCard) => card.heading ?? "Whole draft";

// One view's Coverage cards; the core places every card, so nothing here reads the text.
export function coverageContext(source: CoverageSource) {
  const view = Symbol("view");
  const state = reactive({
    payload: null as CandidatesPayload | null,
    problem: null as string | null,
    busy: false,
    running: false,
    asking: false,
    rejected: null as { card: CoverageCard; row: CoverageRow } | null,
    seeing: null as Seeing | null,
  });
  let timer: ReturnType<typeof setTimeout> | undefined;

  async function load(): Promise<void> {
    try {
      state.payload = await getCandidates(source.draft);
    } catch (error) {
      state.problem = writeProblem(error);
    }
  }

  async function write(action: () => Promise<unknown>): Promise<boolean> {
    state.busy = true;
    state.problem = null;
    try {
      await action();
      return true;
    } catch (error) {
      state.problem = writeProblem(error);
      return false;
    } finally {
      state.busy = false;
      await load();
    }
  }

  async function reject(card: CoverageCard, row: CoverageRow, reason: string | null = null): Promise<void> {
    state.seeing = null;
    if (!(await write(() => rejectCandidate(source.draft, row.citekey, reason)))) return;
    clearTimeout(timer);
    state.rejected = { card, row };
    timer = setTimeout(() => (state.rejected = null), SHOWN);
  }

  const unreject = (citekey: string) => write(() => unrejectCandidate(source.draft, citekey));

  async function undo(): Promise<void> {
    const { row } = state.rejected!;
    state.rejected = null;
    await unreject(row.citekey);
  }

  function addReason(): void {
    const { card, row } = state.rejected!;
    state.rejected = null;
    state.seeing = { card, row, reasoning: true, by: view };
  }

  async function run(): Promise<void> {
    state.asking = false;
    state.running = true;
    await write(() => runCoverage(source.draft));
    state.running = false;
  }

  function rows(): CoverageCardRow[] {
    return (state.payload?.cards ?? []).flatMap((card) => {
      const title = `${where(card)} · ${card.to_judge.length} to judge`;
      const base = { line: card.line, card, group: card.id };
      const judged = card.to_judge.map((row) => ({ ...base, id: `${card.id}:${row.citekey}`, hide: `${card.id}:${row.citekey}`, title, worst: 1 / row.best_rank, kind: "judge" as const, candidate: row, rejection: null }));
      const rejected = card.rejected.map((row) => ({ ...base, id: `${card.id}:rejected:${row.citekey}`, title, worst: 0, kind: "rejected" as const, candidate: null, rejection: row }));
      const done = judged.length ? [] : [{ ...base, id: `${card.id}:done`, worst: 0, kind: "done" as const, quiet: true, candidate: null, rejection: null }];
      return [...judged, ...done, ...rejected];
    });
  }

  watch(() => source.enabled && source.reads, (reads) => reads && load(), { immediate: true });
  watch(() => source.saves, load);

  const see = (card: CoverageCard, row: CoverageRow, reasoning = false) => (state.seeing = { card, row, reasoning, by: view });
  return reactive({ ...toRefs(state), view, rows, reject, unreject, undo, addReason, run, see });
}

export const COVERAGE: InjectionKey<ReturnType<typeof coverageContext>> = Symbol("coverage");
