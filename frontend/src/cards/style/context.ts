import { computed, type InjectionKey, reactive, ref, watch } from "vue";

import type { Editor } from "@/editor/codemirror";
import type { Choice, StyleFinding } from "@/editor/findings";

import { FIXED, settledBy } from "@/cards/settled";
import type { CardRow } from "@/cards/types";

import { useDismissals } from "./dismissals";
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
  // Until the next style run, which replaces the findings.
  const done = ref(new Set<string>());
  const { forget, ...dismissals } = useDismissals(
    () => source.draft,
    (id, dismissal) => {
      source.editor!.quiet(id, dismissal !== null);
      void preferences.read();
    },
  );
  const { dismissalOf } = dismissals;

  watch(
    () => source.findings,
    (findings) => {
      source.editor?.track(STYLE_NAME, findings.flatMap(({ id, line, sentence }) => (sentence ? [{ id, line, span: sentence }] : [])));
      done.value = new Set();
      forget();
    },
  );

  // Not saved, or saved and not checked again.
  const edited = (id: string): boolean => {
    void source.revision;
    return source.editor !== null && (source.editor.unsaved(STYLE_NAME, id) || source.editor.saved(STYLE_NAME, id));
  };
  // An undone fix is none.
  const fixed = computed(() => new Set([...done.value].filter(edited)));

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

  return reactive({ select: (card: StyleFinding) => source.editor!.select(card.id), preferences, fixed, settledOf, fitting, fix, ...dismissals });
}

export type StyleContext = ReturnType<typeof styleContext>;
export const STYLE: InjectionKey<StyleContext> = Symbol("style cards");
