import { computed, onScopeDispose, ref } from "vue";

import { listBackups } from "@/api/backups";
import { Refusal } from "@/api/client";
import type { DossierBackupsPayload } from "@/api/generated/draft/dossier/backups";
import { writeProblem } from "@/api/problems";

const WAITS = [1000, 2000, 4000, 8000];

// The slow lane drops a list that is already being read, and one past its queue: both pass by themselves.
async function patiently(draft: string, wanted: () => boolean): Promise<DossierBackupsPayload> {
  for (const wait of WAITS) {
    try {
      return await listBackups(draft);
    } catch (error) {
      if (!(error instanceof Refusal) || error.refusal?.reason !== "conflict") throw error;
      await new Promise((done) => setTimeout(done, wait));
      if (!wanted()) throw error;
    }
  }
  return listBackups(draft);
}

export function useBackups(draft: string) {
  const found = ref<DossierBackupsPayload | null>(null);
  const reading = ref(false);
  const unread = ref("");
  // The file a backup or an upload made, by its name in the project folder.
  const made = ref<string | null>(null);
  // The draft's name in a backup, which only the server gives.
  const name = computed(() => found.value?.name ?? null);
  let asked = 0;
  let gone = false;

  async function load(): Promise<void> {
    // A write may end after the person has left.
    if (gone) return;
    const mine = ++asked;
    const wanted = () => mine === asked && !gone;
    reading.value = true;
    try {
      const answer = await patiently(draft, wanted);
      if (!wanted()) return;
      found.value = answer;
      unread.value = "";
    } catch (error) {
      if (!wanted()) return;
      unread.value = writeProblem(error);
    }
    reading.value = false;
  }

  onScopeDispose(() => (gone = true));
  return { found, reading, unread, made, name, load };
}

export type Backups = ReturnType<typeof useBackups>;
