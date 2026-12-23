import { ref, shallowRef } from "vue";

import { placeFeedback } from "@/api/feedback";
import { writeProblem } from "@/api/problems";
import type { SourcesSource, Spans } from "@/cards/sources/shared";
import type { ClaimSpan } from "@/editor/tracked";

export const MOVED = "The sentence no longer reads as it did; nothing was changed.";

export interface FollowSource extends Pick<SourcesSource, "draft" | "revision" | "saves" | "reads" | "enabled" | "expect"> {
  editor: (Spans & { reads(owner: string, id: string, match: string): boolean }) | null;
  // The editor holds text that is not on disk.
  dirty: boolean;
}

// What an agent wrote on a sentence, held in this page's memory. `accepted`: its rewrite was put in the editor's text,
// and no Save has taken it. Undo may have taken it out again.
export interface Followed {
  id: string;
  line: number;
  span: ClaimSpan | null;
  quote: string;
  accepted: boolean;
}

// `quote`: whether the sentence is what it was when the agent quoted it, as it is again after an Undo.
export type Reads = (id: string, quote: string) => boolean;

export function inText(one: Followed, reads: Reads): boolean {
  return one.accepted && !reads(one.id, one.quote);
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

  const reads: Reads = (id, quote) => source.editor!.reads(kind.name, id, quote);
  const accepted = (one: T) => inText(one, reads);
  const touched = (one: T) => source.editor!.unsaved(kind.name, one.id) || source.editor!.saved(kind.name, one.id);
  const edited = (one: T) => stale.value || (touched(one) && !reads(one.id, one.quote));
  function rows(): { held: T; accepted: boolean; edited: boolean }[] {
    void source.revision;
    if (!source.editor || !source.enabled) return [];
    return kind
      .of(source.draft)
      .filter((one) => placed.value.has(one.id))
      .map((held) => ({ held, accepted: accepted(held), edited: edited(held) }));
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
      source.editor!.track(kind.name, held.map(({ id, line, span }) => ({ id, line, span: same ? span : null })));
      placed.value = new Set(held.map((one) => one.id));
    } catch (error) {
      if (mine === asked) problem.value = `The ${kind.many} could not be placed: ${writeProblem(error)}`;
    }
  }

  function accept(one: T, text: string): void {
    const landed = source.editor!.replaceClaim!(kind.name, one.id, one.quote, text);
    missed.value = landed ? null : one.id;
    if (landed) one.accepted = true;
  }

  return { problem, missed, rows, place, accept, accepted };
}
