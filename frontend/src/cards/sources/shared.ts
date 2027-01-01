import { computed, reactive, watch } from "vue";

import type { SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { writeProblem } from "@/api/problems";
import { getSources } from "@/api/sources";
import { type Accepted, useAccepting } from "@/cards/accepting";
import { useOutsideChanges } from "@/cards/outside";
import { perDraft } from "@/cards/perDraft";
import { type CardSource, place } from "@/cards/placed";

import { useNudges } from "./nudges";
import { useSourceRuns } from "./runs";

// `outdated`: the cards were read from a newer file than the view shows.
export interface SourcesSource extends CardSource {
  outdated?: (fingerprint: string) => void;
}

export interface Seeing {
  card: SourceCard;
  other: boolean;
  // The view that opened it, which alone draws it.
  by: symbol;
}

// A paper opened with no card's evidence, and why it starts at its beginning.
export interface Bare {
  citekey: string;
  reason: string;
  by: symbol;
}

interface AcceptedSource extends Accepted {
  citekey: string;
}

export const keyOf = (card: SourceCard) => card.key;
export const SOURCES_NAME = "Sources";

function createShared(draft: string, enabled: boolean) {
  const runs = useSourceRuns();
  const views = new Set<SourcesSource>();
  const state = reactive({
    payload: null as SourcesPayload | null,
    busy: false,
    trouble: null as string | null,
    accepted: null as AcceptedSource | null,
    seeing: null as Seeing | null,
    bare: null as Bare | null,
  });
  const { nudge, want } = useNudges({ draft, views, state, runs });
  let asked = 0;
  let loading = false;
  const accepting = useAccepting({ draft, state, reread: () => load(true) });
  const checking = computed(() => Boolean(runs.checking[draft]));
  const running = computed(() => Boolean(runs.running[draft]));
  const problem = computed(() => state.trouble ?? runs.checkProblems[draft] ?? runs.problems[draft] ?? null);

  // `fresh`: the answer to a re-check, which is not asked for again however it reads. Only the latest answer is
  // kept, so an earlier one that arrives late never places cards.
  async function load(fresh = false): Promise<void> {
    const mine = ++asked;
    loading = true;
    try {
      const found = await getSources(draft);
      if (mine !== asked) return;
      views.forEach((view) => {
        place(view, SOURCES_NAME, keyOf, found);
        // A view showing older text than the cards just read is told.
        if (view.editor && found.fingerprint !== view.expect) view.outdated?.(found.fingerprint);
      });
      state.payload = found;
      state.trouble = null;
      if (found.fingerprint !== runs.checked[draft]) runs.checked[draft] = null;
      if (found.provenance_report === "current") runs.checkProblems[draft] = null;
      if (found.recheck_running) {
        if (!checking.value) void follow("checking", (later) => !later.recheck_running, false);
      } else if (!fresh) nudge();
      if (found.support_running && !running.value) void follow("running", (later) => !later.support_running, true);
    } catch (error) {
      if (mine === asked) state.trouble = writeProblem(error);
    } finally {
      if (mine === asked) {
        loading = false;
        accepting.settled();
      }
    }
  }

  // Once a run an earlier page started has ended, the cards are read again; after a re-check, one is sent only if
  // the report is still not current.
  async function follow(flag: "checking" | "running", ended: (found: SourcesPayload) => boolean, fresh: boolean): Promise<void> {
    await runs.following(draft, flag, ended);
    await load(fresh);
  }

  // A view that holds the file again: placed on the cards in hand, which are asked for again when they were read
  // from other text than it now shows.
  function join(view: SourcesSource): void {
    const found = state.payload;
    if (!found) {
      if (!loading) void load();
      return;
    }
    place(view, SOURCES_NAME, keyOf, found);
    if (found.fingerprint !== view.expect) void load();
    else nudge();
  }

  function accept(card: SourceCard): Promise<void> {
    const ids = card.agenda_ids.filter((id) => !card.accepted_ids.includes(id));
    return accepting.accept(card.agenda_ids, { citekey: card.citekey, line: card.line, ids });
  }

  function dismiss(): void {
    state.trouble = null;
    runs.dismiss(draft);
  }

  function support(): void {
    const { support_modified, support_formats } = state.payload!;
    void runs.support(draft, support_modified, support_formats);
  }

  // A save moves the text the cards are placed against: an answer asked for before it is dropped.
  function saved(fingerprint: string): void {
    asked++;
    void runs.recheck(draft, fingerprint);
  }

  watch(() => runs.finished[draft], () => enabled && void load(true));
  const quiet = useOutsideChanges({ draft, enabled }, ["provenance", "support"], () => void load());
  function stop(): void {
    asked++;
    accepting.stop();
    quiet();
  }
  const halt = () => runs.stop(draft);
  return { halt, state, views, checking, running, problem, join, nudge, want, accept, unaccept: accepting.unaccept, undo: accepting.undo, dismiss, support, saved, stop };
}

export const useSharedSources = perDraft<SourcesSource, ReturnType<typeof createShared>>(createShared);
