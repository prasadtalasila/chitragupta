import { computed, onScopeDispose, ref, type ShallowRef } from "vue";

import { getStyle, getStyleLive } from "@/api/draftText";
import { writeProblem } from "@/api/problems";
import type { Editor } from "@/editor/codemirror";
import { liveFindings, SPELLING, type StyleFinding, styleFindings } from "@/editor/findings";

const IDLE = 1000;

// The latest `draft style` run over the draft in the editor, its spelling replaced by the typing runs since.
// `silenced`: how many findings the preferences left out. `unchecked`: why spelling was not checked.
// `typing`: false for an editor whose text has no typing checks, as a dossier's own file.
export function useStyleRun(draft: () => string, editor: ShallowRef<Editor | null>, typing = true) {
  const checked = ref<StyleFinding[]>([]);
  const typedSince = ref<StyleFinding[] | null>(null);
  const findings = computed(() => (typedSince.value ? [...checked.value.filter((one) => one.rule !== SPELLING || one.dismissed), ...typedSince.value] : checked.value));
  const silenced = ref(0);
  const running = ref(false);
  const problem = ref<string | null>(null);
  const unchecked = ref<string | null>(null);
  let language = "";
  let turn = 0;
  // Moves when the text is replaced: a typing run from before it is dropped.
  let era = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let flying = false;
  let again = false;

  // The browser's own checker stays on until the core has checked the spelling, or a word is underlined twice.
  function spoke(why: string | null): void {
    unchecked.value = why;
    editor.value!.setSpelling(why !== null, language);
  }

  // `text`: what the run reads. Typed over before it answers, the spans already shown are kept instead.
  async function run(text: string): Promise<void> {
    const mine = ++turn;
    running.value = true;
    problem.value = null;
    try {
      const payload = await getStyle(draft());
      if (mine !== turn || editor.value!.text() !== text) return;
      const found = styleFindings(payload, text);
      editor.value!.mark(found);
      checked.value = found;
      typedSince.value = null;
      silenced.value = payload.drafts.reduce((sum, report) => sum + report.silenced, 0);
      language = payload.drafts[0]!.language ?? "";
      // `vale_error` too: with no Vale, spelling was not run and has no error of its own.
      spoke(payload.drafts[0]!.spelling_error ?? payload.drafts[0]!.vale_error);
    } catch (error) {
      if (mine === turn) problem.value = `draft style could not run: ${writeProblem(error)}`;
    } finally {
      if (mine === turn) running.value = false;
    }
  }

  // Never two at once: one asked for meanwhile runs after.
  async function recheck(): Promise<void> {
    clearTimeout(timer);
    if (flying) return void (again = true);
    flying = true;
    const mine = era;
    const text = editor.value!.text();
    try {
      const payload = await getStyleLive(draft(), text);
      if (mine !== era || editor.value!.text() !== text) return;
      if (payload.warnings.length) return spoke(payload.warnings.join(" "));
      const found = liveFindings(payload, text);
      editor.value!.replaceRule(SPELLING, found);
      typedSince.value = found;
      spoke(null);
    } catch (error) {
      if (mine === era) spoke(`spelling was not checked: ${writeProblem(error)}`);
    } finally {
      flying = false;
      if (again) {
        again = false;
        void recheck();
      }
    }
  }

  function typed(): void {
    if (!typing) return;
    clearTimeout(timer);
    again = false;
    timer = setTimeout(() => void recheck(), IDLE);
  }

  function stop(): void {
    clearTimeout(timer);
    again = false;
    era++;
  }

  function clear(): void {
    stop();
    editor.value!.mark([]);
    checked.value = [];
    typedSince.value = null;
    silenced.value = 0;
  }

  onScopeDispose(stop);

  return { findings, checked, silenced, running, problem, unchecked, run, recheck, typed, clear };
}
