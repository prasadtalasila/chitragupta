import { ref, watch } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import type { PaperDocument } from "@/api/generated/draft/paper";
import { getAt } from "@/api/paperPdf";
import type { Chosen } from "@/outputs/PdfTextLayer.vue";
import { usePaperStore } from "@/stores/paper";

import type { Choice } from "./pdfChoice";

export function usePdfChoice(props: Readonly<{ citekey: string; payload: PaperPayload; changed: boolean }>) {
  const paper = usePaperStore();
  const textless = ref(false);
  const resting = (): Choice => ({ state: props.changed ? "changed" : textless.value ? "textless" : "nothing" });
  const choice = ref<Choice>(resting());
  let asked = 0;

  function rest(): void {
    asked++;
    choice.value = resting();
  }

  function answered(answer: PaperDocument): void {
    const index = answer.focus;
    if (answer.selection !== "one" || index === undefined) {
      choice.value = { state: answer.selection === "several" ? "several" : "none" };
    } else if (props.payload.passages[index]?.text === answer.passages[0]!.text) {
      choice.value = { state: "one", index };
    } else {
      // Re-parsed since this page read it: a pick by this index would file another passage.
      rest();
      void paper.retry(props.citekey);
    }
  }

  async function onChosen(chosen: Chosen | null): Promise<void> {
    rest();
    if (!chosen || props.changed) return;
    const ticket = asked;
    choice.value = { state: "looking" };
    try {
      const answer = await getAt(props.citekey, chosen);
      if (ticket === asked) answered(answer);
    } catch {
      if (ticket === asked) choice.value = { state: "failed" };
    }
  }

  function onPage({ text }: { text: boolean }): void {
    textless.value = !text;
    rest();
  }

  watch([() => props.payload, () => props.changed], rest);
  return { choice, onChosen, onPage };
}
