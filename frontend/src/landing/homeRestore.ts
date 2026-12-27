import { nextTick, ref } from "vue";

import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { useLandingStore } from "@/stores/landing";
import { useShellStore } from "@/stores/shell";
import { useStatusStore } from "@/stores/status";
import { wordsOf } from "@/versions/outcome";

export function useHomeRestore() {
  const landing = useLandingStore();
  const shell = useShellStore();
  const status = useStatusStore();
  const picking = ref(false);
  // The dialog is loaded on first open, and then kept.
  const picked = ref(false);
  const restoring = ref(false);
  const told = ref<string[]>([]);
  const refused = ref("");
  // The paths the last restore wrote, set once the drafts have been read again.
  const written = ref<string[]>();

  function pick(): void {
    told.value = [];
    refused.value = "";
    picked.value = true;
    picking.value = true;
  }

  async function reread(paths?: string[]): Promise<void> {
    void landing.loadReviews();
    void status.revisit();
    await landing.load();
    written.value = paths;
  }

  // `kept`: the server's words for where the file is.
  async function restore(archive: string, kept: string): Promise<void> {
    restoring.value = true;
    shell.said = "";
    try {
      const result = await confirmThen("/api/draft/dossier/restore/force", { archive }, { action: "Restore", open: false });
      if (result) void reread([...(result.payload.new as string[]), ...(result.payload.overwrite as string[])]);
      // Home lists no backups, so only these words say where the file went.
      told.value = result ? ["Done: Restore", ...wordsOf(result)] : ["Nothing was restored.", kept];
      const [first, ...rest] = told.value;
      shell.said = [rest.length && result ? `${first}.` : first, ...rest].join(" ");
    } catch (error) {
      // A refused restore may still have written some drafts.
      void reread();
      refused.value = writeProblem(error);
    }
    restoring.value = false;
    await nextTick();
    if (document.activeElement === document.body) document.querySelector<HTMLElement>("[data-home-restore]")?.focus();
  }

  return { picking, picked, restoring, told, refused, written, pick, restore };
}
