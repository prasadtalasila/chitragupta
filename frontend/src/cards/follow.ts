import { ref, shallowRef, watch } from "vue";

import { placeFeedback } from "@/api/feedback";
import { writeProblem } from "@/api/problems";
import type { FeedbackEvent } from "@/api/generated/webapp/agent-event";
import type { SourcesSource, Spans } from "@/cards/sources/shared";
import type { ClaimSpan } from "@/editor/tracked";

import { ACCEPTED, settledBy } from "./settled";

export const MOVED = "The sentence no longer reads as it did; nothing was changed.";

export interface FollowSource extends Pick<SourcesSource, "draft" | "revision" | "saves" | "reads" | "enabled" | "expect"> {
  editor:
    | (Spans & { reads(owner: string, id: string, match: string): boolean; claim(owner: string, id: string): string | null; holds(owner: string, id: string): boolean | null })
    | null;
  // The editor holds text that is not on disk.
  dirty: boolean;
}

// A rewrite as the person accepted it, which is what a Save names. `text`: with the line breaks it went in with.
export interface Taken {
  id: string;
  quote: string;
  text: string;
  run: FeedbackEvent["run"];
}

// What an agent wrote on a sentence, held in this page's memory. `accepted`: `taken` is in the editor's text, and no
// Save has written it. An Undo takes it out and a Redo puts it back, so `taken` stays.
export interface Followed {
  id: string;
  line: number;
  span: ClaimSpan | null;
  quote: string;
  accepted: boolean;
  taken: Taken | null;
}

// `name`: the card type its rows are tracked under. `keyOf`: the id the place route takes, eight hex digits.
export interface Kind<T extends Followed> {
  name: string;
  many: string;
  of(draft: string): T[];
  keep(draft: string, held: T[]): void;
  keyOf(one: T): string;
}

export function useFollowed<T extends Followed>(source: FollowSource, kind: Kind<T>) {
  // Those this editor knows the place of: none is drawn before the server has said where it is.
  const placed = shallowRef(new Set<string>());
  // The file is newer than the editor's text, so where a sentence is here is not known.
  const stale = ref(false);
  const problem = ref<string | null>(null);
  const missed = ref<string | null>(null);
  let asked = 0;

  const reads = (id: string, quote: string) => source.editor!.reads(kind.name, id, quote);
  const touched = (one: T) => source.editor!.unsaved(kind.name, one.id) || source.editor!.saved(kind.name, one.id);
  const edited = (one: T) => stale.value || (touched(one) && !reads(one.id, one.quote));
  const settledOf = (one: T) => (one.accepted ? ACCEPTED : settledBy(edited(one) && source.dirty, edited(one)));
  function rows(): { held: T; accepted: boolean; edited: boolean; settled: string | null }[] {
    void source.revision;
    if (!source.editor || !source.enabled) return [];
    return kind
      .of(source.draft)
      .filter((one) => placed.value.has(one.id))
      .map((held) => ({ held, accepted: held.accepted, edited: edited(held), settled: settledOf(held) }));
  }

  // The file on disk is what the server reads. One it no longer holds is gone, unless the editor shows an older text:
  // then each stays at its line as edited until the editor reads the file again.
  async function place(): Promise<void> {
    const mine = ++asked;
    const before = kind.of(source.draft);
    if (!before.length) return;
    problem.value = null;
    try {
      const found = await placeFeedback(source.draft, Object.fromEntries(before.map((one) => [kind.keyOf(one), one.quote])));
      if (mine !== asked) return;
      const same = found.fingerprint === source.expect;
      const places = new Map(found.places.map(({ id, line, span, quote }) => [id, { line, span, quote }]));
      const held = kind
        .of(source.draft)
        .filter((one) => !same || places.has(kind.keyOf(one)))
        .map((one) => ({ ...one, ...(same ? places.get(kind.keyOf(one)) : {}), accepted: one.accepted && source.dirty }));
      stale.value = !same;
      kind.keep(source.draft, held);
      source.editor!.track(kind.name, held.map(({ id, line, span, accepted }) => ({ id, line, span: same ? span : null, taken: accepted })));
      placed.value = new Set(held.map((one) => one.id));
    } catch (error) {
      if (mine === asked) problem.value = `The ${kind.many} could not be placed: ${writeProblem(error)}`;
    }
  }

  function accept(one: T, id: string, text: string, run: Taken["run"]): void {
    const landed = source.editor!.replaceClaim!(kind.name, one.id, one.quote, text);
    missed.value = landed ? null : one.id;
    if (landed) Object.assign(one, { accepted: true, taken: { id, quote: one.quote, text: source.editor!.claim(kind.name, one.id)!, run } });
  }

  // The editor follows its own replacement through Undo and Redo: the words alone cannot tell one card's from
  // another's that says the same.
  function undone(): void {
    if (!source.editor || !source.enabled) return;
    for (const one of kind.of(source.draft)) {
      const held = one.taken && source.editor.holds(kind.name, one.id);
      if (typeof held === "boolean") one.accepted = held;
    }
  }
  watch(() => source.revision, undone, { flush: "sync" });

  return { problem, missed, rows, place, accept };
}
