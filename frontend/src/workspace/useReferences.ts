import { computed, type ComputedRef, type Ref } from "vue";

import { getDraftText } from "@/api/draftText";
import type { StepsEntry, StepTask } from "@/api/generated/draft/dossier/status";
import type { GatePayload } from "@/api/generated/draft/gate";
import { confirmThen } from "@/authored/confirm";
import { SAVE_FIRST } from "@/carry/labels";
import { TASK_MARKS } from "@/steps/marks";
import { useConsoleStore } from "@/stores/console";
import { useOutcomeStore } from "@/stores/outcome";

import type { MenuAction } from "./moreActions";
import { TOOL_NAMES } from "./toolNames";

const TEX = "Markdown drafts only: the document that includes a LaTeX draft holds its references.";

// `references`: the draft itself is shown, and none of its dossier's files.
interface Props {
  draft: string;
  entry: StepsEntry | null;
  expect: string;
  dirty?: boolean;
  references?: boolean;
}

// References…, the menu's last item at every width, and whether it waits. `wrote`: the draft on disk is another now.
export function useReferences<B extends string>(props: Props, busy: Ref<B | "references" | null>, task: () => StepTask | null, wrote: () => void): { action: ComputedRef<MenuAction[]>; pending: ComputedRef<string | null> } {
  const log = useConsoleStore();
  const outcomes = useOutcomeStore();
  const found = computed(() => (props.references ? task() : null));

  async function write(): Promise<void> {
    busy.value = "references";
    const { draft, expect } = props;
    const field = { name: "heading", label: "Heading", required: false, start: props.entry?.references_heading ?? "References" };
    try {
      const result = await confirmThen("/api/draft/references", { draft }, { action: "Write the references", field, open: false });
      if (!result) return;
      const entry = log.last!.id;
      wrote();
      // The line shows a result about the text on disk alone, which is now another.
      const now = await getDraftText(draft).catch(() => ({ expect }));
      outcomes.check(draft, result.gate as GatePayload, now.expect, entry, String(result.payload.said));
    } catch (error) {
      outcomes.refused(draft, error, expect, log.last!.id);
    } finally {
      busy.value = null;
    }
  }

  const action = computed<MenuAction[]>(() => {
    if (!props.references) return [];
    const note = props.draft.endsWith(".tex") ? TEX : props.dirty ? SAVE_FIRST : null;
    const mark = found.value && TASK_MARKS[found.value.state];
    return [{ id: "references", label: TOOL_NAMES.references.label, title: TOOL_NAMES.references.command, apart: true, mark, disabled: note !== null || busy.value !== null, note, run: () => void write() }];
  });
  return { action, pending: computed(() => (found.value?.state === "pending" ? "references" : null)) };
}
