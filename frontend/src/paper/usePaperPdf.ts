import { computed, ref, shallowRef, watch } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import type { PdfPayload } from "@/api/generated/corpus/pdf";

import type { View } from "./ViewSwitch.vue";

export const NOT_FOUND_OUT = "The PDF could not be looked up.";

// One paper's PDF: where it is once its passages are read, and its bytes once PDF is pressed.
export function usePaperPdf(paper: () => PaperPayload | null) {
  const view = ref<View>("text");
  const info = shallowRef<PdfPayload | "failed" | null>(null);
  const blob = shallowRef<Blob | null>(null);
  const failed = ref(false);
  let asked = 0;

  const why = computed(() => {
    if (info.value === null) return "";
    return info.value === "failed" ? NOT_FOUND_OUT : info.value.reason;
  });
  const changed = computed(() => info.value !== null && info.value !== "failed" && info.value.changed);

  async function load(): Promise<void> {
    const citekey = paper()?.citekey;
    if (view.value !== "pdf" || blob.value || !citekey) return;
    const ticket = asked;
    failed.value = false;
    try {
      const bytes = await (await import("@/api/paperPdf")).getPdf(citekey);
      if (ticket === asked) blob.value = bytes;
    } catch {
      if (ticket === asked) failed.value = true;
    }
  }

  function drop(): void {
    view.value = "text";
    info.value = null;
    blob.value = null;
  }

  // A job that ends reads the open paper again: its PDF keeps its page and zoom unless the file is another one.
  function take(answer: PdfPayload | "failed"): void {
    const had = info.value === "failed" ? null : info.value;
    if (answer === "failed" && had) return;
    if (answer === "failed" || answer.stamp !== had?.stamp) blob.value = null;
    info.value = answer;
    if (why.value !== null) view.value = "text";
  }

  async function look(found: PaperPayload | null): Promise<void> {
    const ticket = ++asked;
    if (!found) return;
    let answer: PdfPayload | "failed";
    try {
      answer = await (await import("@/api/paperPdf")).getPdfInfo(found.citekey);
    } catch {
      answer = "failed";
    }
    if (ticket !== asked) return;
    take(answer);
    await load();
  }

  watch(paper, (now, before) => {
    if (now?.citekey !== before?.citekey) drop();
    void look(now);
  }, { immediate: true });
  watch(view, load);

  return { view, why, changed, blob, failed, load };
}
