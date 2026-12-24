import { ref, type ShallowRef } from "vue";

import { getStyle } from "@/api/draftText";
import { writeProblem } from "@/api/problems";
import type { Editor } from "@/editor/codemirror";
import { type StyleFinding, styleFindings } from "@/editor/findings";

// The latest `draft style` run over the draft in the editor. `silenced`: how many findings the preferences left out.
export function useStyleRun(draft: () => string, editor: ShallowRef<Editor | null>) {
  const findings = ref<StyleFinding[]>([]);
  const silenced = ref(0);
  const running = ref(false);
  const problem = ref<string | null>(null);
  let turn = 0;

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
      findings.value = found;
      silenced.value = payload.drafts.reduce((sum, report) => sum + report.silenced, 0);
    } catch (error) {
      if (mine === turn) problem.value = `draft style could not run: ${writeProblem(error)}`;
    } finally {
      if (mine === turn) running.value = false;
    }
  }

  function clear(): void {
    editor.value!.mark([]);
    findings.value = [];
    silenced.value = 0;
  }

  return { findings, silenced, running, problem, run, clear };
}
