import { computed, type InjectionKey, reactive, ref, watch } from "vue";

import { dismissStyle, restoreStyle } from "@/api/draftText";
import type { Dismissal } from "@/api/generated/draft/style";
import { loadProblem } from "@/api/problems";
import type { Editor } from "@/editor/codemirror";
import type { Choice, StyleFinding } from "@/editor/findings";
import { useConsoleStore } from "@/stores/console";

import { FIXED, settledBy } from "@/cards/settled";
import type { CardRow } from "@/cards/types";

import { forgetFixes, keepFix } from "./held";
import { usePreferences } from "./preferences";

export const STYLE_NAME = "Style";

export interface StyleRow extends CardRow {
  finding: StyleFinding;
}

// `revision` moves on every change to the text or the editor's geometry; the editor's own state is not reactive.
export interface StyleSource {
  draft: string;
  findings: StyleFinding[];
  editor: Editor | null;
  revision: number;
  // A dossier's own file has no style findings.
  enabled: boolean;
  // Edit view is in view.
  eager: boolean;
  // The editor holds text that is not on disk.
  dirty: boolean;
  saves: number;
  reads: number;
  // The style run: findings the preferences left out of it, one under way, and one more over the text on disk.
  silenced: number;
  running: boolean;
  restyle?(): Promise<void>;
}

export function styleContext(source: StyleSource) {
  // Each lasts until the next style run, which replaces the findings.
  const done = ref(new Set<string>());
  const changed = ref(new Map<string, Dismissal | null>());
  const dismissing = ref<string | null>(null);
  const reason = ref("");
  const busy = ref(false);
  const problem = ref<{ id: string; text: string } | null>(null);

  watch(
    () => source.findings,
    (findings) => {
      source.editor?.track(STYLE_NAME, findings.flatMap(({ id, line, sentence }) => (sentence ? [{ id, line, span: sentence }] : [])));
      done.value = new Set();
      changed.value = new Map();
      dismissing.value = null;
      problem.value = null;
    },
  );

  // Not saved, or saved and not checked again.
  const edited = (id: string): boolean => {
    void source.revision;
    return source.editor !== null && (source.editor.unsaved(STYLE_NAME, id) || source.editor.saved(STYLE_NAME, id));
  };
  // An undone fix is none.
  const fixed = computed(() => new Set([...done.value].filter(edited)));

  const dismissalOf = (card: StyleFinding) => (changed.value.has(card.id) ? changed.value.get(card.id) : card.dismissed);
  // Another finding's fix changed the sentence, and this one's own words still stand: its fix still applies.
  const besideFix = (card: StyleFinding) =>
    source.findings.some((one) => fixed.value.has(one.id) && JSON.stringify(one.sentence) === JSON.stringify(card.sentence)) &&
    source.editor!.fits(card.id, card.match, { label: "", text: "", lead: "", trail: "", replacement: "" });
  const settledOf = (card: StyleFinding): string | null => {
    if (fixed.value.has(card.id)) return FIXED;
    if (dismissalOf(card) || !edited(card.id) || besideFix(card)) return null;
    return settledBy(source.editor!.unsaved(STYLE_NAME, card.id), true);
  };
  const preferences = usePreferences(source, (card) => !dismissalOf(card) && !fixed.value.has(card.id));
  // Text with no change in it holds no fix, as after a Discard.
  watch(
    () => source.reads,
    () => {
      if (source.enabled && !source.dirty) forgetFixes(source.draft);
    },
  );
  // The card's choices that still fit the text.
  const fitting = (card: StyleFinding) => {
    void source.revision;
    return (card.choices ?? []).filter((choice) => source.editor!.fits(card.id, card.match, choice));
  };

  function fix(card: StyleFinding, choice: Choice): void {
    source.editor!.applyFix(card.id, card.match, choice);
    done.value = new Set(done.value).add(card.id);
    keepFix(source.draft, { id: card.id, rule: card.rule, match: card.match, replacement: choice.replacement });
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
      useConsoleStore().payload(payload, false);
      changed.value = new Map(changed.value).set(card.id, dismissal);
      source.editor!.quiet(card.id, dismissal !== null);
      dismissing.value = null;
      void preferences.read();
    } catch (error) {
      useConsoleStore().refused(verb, error, false);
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

  return reactive({ select: (card: StyleFinding) => source.editor!.select(card.id), preferences, fixed, settledOf, dismissing, reason, busy, problem, dismissalOf, fitting, fix, startDismiss, dismiss, restore });
}

export type StyleContext = ReturnType<typeof styleContext>;
export const STYLE: InjectionKey<StyleContext> = Symbol("style cards");
