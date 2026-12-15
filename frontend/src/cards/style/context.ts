import { type InjectionKey, reactive, ref, watch } from "vue";

import { dismissStyle, restoreStyle } from "@/api/draftText";
import type { Dismissal } from "@/api/generated/draft/style";
import { loadProblem } from "@/api/problems";
import type { Editor } from "@/editor/codemirror";
import type { Choice, StyleFinding } from "@/editor/findings";
import { useConsoleStore } from "@/stores/console";

import type { CardRow } from "@/cards/types";

export interface StyleRow extends CardRow {
  finding: StyleFinding;
}

// `revision` moves on every change to the text or the editor's geometry; the editor's own state is not reactive.
export interface StyleSource {
  draft: string;
  findings: StyleFinding[];
  editor: Editor | null;
  revision: number;
}

export function styleContext(source: StyleSource) {
  // Each lasts until the next style run, which replaces the findings.
  const fixed = ref(new Set<string>());
  const changed = ref(new Map<string, Dismissal | null>());
  const dismissing = ref<string | null>(null);
  const reason = ref("");
  const busy = ref(false);
  const problem = ref<{ id: string; text: string } | null>(null);

  watch(
    () => source.findings,
    () => {
      fixed.value = new Set();
      changed.value = new Map();
      dismissing.value = null;
      problem.value = null;
    },
  );

  const dismissalOf = (card: StyleFinding) => (changed.value.has(card.id) ? changed.value.get(card.id) : card.dismissed);
  // The card's choices that still fit the text.
  const fitting = (card: StyleFinding) => {
    void source.revision;
    return (card.choices ?? []).filter((choice) => source.editor!.fits(card.id, card.match, choice));
  };

  function fix(card: StyleFinding, choice: Choice): void {
    source.editor!.applyFix(card.id, card.match, choice);
    fixed.value = new Set(fixed.value).add(card.id);
  }

  function startDismiss(card: StyleFinding): void {
    dismissing.value = card.id;
    reason.value = "";
  }

  async function send(card: StyleFinding, verb: string, write: () => Promise<{ payload: object; dismissal: Dismissal | null }>): Promise<void> {
    busy.value = true;
    problem.value = null;
    try {
      const { payload, dismissal } = await write();
      useConsoleStore().payload(payload);
      changed.value = new Map(changed.value).set(card.id, dismissal);
      source.editor!.quiet(card.id, dismissal !== null);
      dismissing.value = null;
    } catch (error) {
      useConsoleStore().refused(verb, error);
      problem.value = { id: card.id, text: loadProblem(error, "list") ?? "The server is not answering." };
    } finally {
      busy.value = false;
    }
  }

  function dismiss(card: StyleFinding): Promise<void> {
    return send(card, "draft style dismiss", async () => {
      const payload = await dismissStyle(source.draft, card.id, reason.value.trim());
      return { payload, dismissal: { reason: payload.dismissed.reason, date: payload.dismissed.date } };
    });
  }

  function restore(card: StyleFinding): Promise<void> {
    return send(card, "draft style restore", async () => ({ payload: await restoreStyle(source.draft, card.id), dismissal: null }));
  }

  return reactive({ select: (card: StyleFinding) => source.editor!.select(card.id), fixed, dismissing, reason, busy, problem, dismissalOf, fitting, fix, startDismiss, dismiss, restore });
}

export type StyleContext = ReturnType<typeof styleContext>;
export const STYLE: InjectionKey<StyleContext> = Symbol("style cards");
