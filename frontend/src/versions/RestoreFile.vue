<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, shallowRef, watch } from "vue";

import { uploadBackup } from "@/api/backups";
import limit from "@/api/generated/webapp/upload-limit.json";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import BackupName from "./BackupName.vue";
import { useOpener } from "./opener";

const ONE = "Drop one file, the backup itself.";
const FOLDER = "That is a folder. Drop the backup file itself.";

// With a draft, the server refuses a backup that does not hold it.
const props = defineProps<{ draft?: string }>();
const open = defineModel<boolean>("open", { required: true });
// The name the server kept the file under, and its words for that. Nothing is restored: whoever hears this asks the person first.
// Stopped: an upload the person cancelled, whose file the server may have kept by then.
const emit = defineEmits<{ uploaded: [archive: string, said: string]; stopped: [] }>();
const { opened, closed } = useOpener();
const picker = ref<HTMLInputElement | null>(null);
const file = shallowRef<File | null>(null);
const sending = shallowRef<AbortController | null>(null);
const problem = ref("");

function take(found: File): void {
  // Before it is sent: a server that refuses a body part way may close the connection before its words arrive.
  const large = found.size > limit.bytes;
  file.value = large ? null : found;
  problem.value = large ? limit.said : "";
}

function picked(): void {
  const box = picker.value!;
  const [found] = [...box.files!];
  // Emptied, so that choosing the same file again is a change.
  box.value = "";
  if (found) take(found);
}

function dropped(event: DragEvent): void {
  if (sending.value) return;
  const { files, items } = event.dataTransfer!;
  const folder = [...items].some((item) => item.webkitGetAsEntry()?.isDirectory);
  if (files.length === 1 && !folder) return take(files[0]!);
  file.value = null;
  problem.value = folder ? FOLDER : ONE;
}

async function send(): Promise<void> {
  if (sending.value) return;
  const mine = new AbortController();
  sending.value = mine;
  problem.value = "";
  try {
    const { archive, said } = await uploadBackup(file.value!, mine.signal, props.draft);
    if (mine.signal.aborted) return;
    sending.value = null;
    open.value = false;
    // The confirmation opens next, and two dialogs at once would both hold focus.
    await nextTick();
    emit("uploaded", archive, said);
  } catch (error) {
    if (mine.signal.aborted) return;
    problem.value = writeProblem(error, "file");
    sending.value = null;
  }
}

function stop(): void {
  sending.value?.abort();
  sending.value = null;
}

const prevent = (event: Event) => event.preventDefault();

// The browser opens a file dropped beside the dialog in place of the webapp.
function guard(on: boolean): void {
  for (const name of ["dragover", "drop"]) {
    if (on) window.addEventListener(name, prevent);
    else window.removeEventListener(name, prevent);
  }
}

watch(open, (shown) => {
  guard(shown);
  if (shown) return;
  if (sending.value) emit("stopped");
  stop();
  file.value = null;
  problem.value = "";
});
guard(open.value);
onBeforeUnmount(() => {
  guard(false);
  stop();
});
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent data-restore-file @open-auto-focus="opened" @close-auto-focus="closed" @dragover.prevent @drop.prevent="dropped">
      <DialogHeader>
        <DialogTitle>Restore from a file</DialogTitle>
        <DialogDescription>Choose a backup made by chitragupta, a name ending in .tar.gz. It is kept in the project folder, and you see what it would change before any draft is written.</DialogDescription>
      </DialogHeader>
      <div data-restore-drop class="flex flex-wrap items-center justify-center gap-2 rounded-md border-2 border-dashed px-3 py-8 text-sm">
        <span>Drop the file here, or</span>
        <Button data-restore-choose size="sm" variant="outline" :disabled="sending !== null" @click="picker!.click()">Choose a file…</Button>
        <input ref="picker" type="file" hidden accept=".gz,.tgz,application/gzip,application/x-gzip" aria-label="Backup file" @change="picked" />
      </div>
      <p role="status" class="text-sm wrap-anywhere empty:hidden"><template v-if="sending">Uploading…</template><BackupName v-else-if="file" :name="file.name" /></p>
      <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
      <DialogFooter class="sm:items-center">
        <p v-if="!file" id="restore-needs" class="text-muted-foreground text-xs sm:me-auto">Choose a file first.</p>
        <DialogClose as-child>
          <Button variant="outline" data-restore-cancel>Cancel</Button>
        </DialogClose>
        <!-- Never disabled while it sends: the button would lose focus to the page behind. -->
        <Button data-restore-send class="aria-disabled:opacity-50" :disabled="!file" :aria-describedby="file ? undefined : 'restore-needs'" :aria-disabled="sending !== null || undefined" @click="send">Continue</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
