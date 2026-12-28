<script setup lang="ts">
import { defineAsyncComponent, nextTick, ref, watch } from "vue";

import { getOutput } from "@/api/outputs";
import { Button } from "@/components/ui/button";
import { save } from "@/outputs/files";

import BackUpEverything from "./BackUpEverything.vue";
import BackupName from "./BackupName.vue";
import type { Backups } from "./backups";
import { whenOf } from "./format";
import { type Runs, WAIT } from "./runs";

const RestoreFile = defineAsyncComponent(() => import("./RestoreFile.vue"));

const props = defineProps<{ draft: string; backups: Backups; runs: Runs; everything: string }>();
const emit = defineEmits<{ all: [rendered: boolean]; restore: [archive: string]; uploaded: [archive: string] }>();
const { found, reading, unread, made, name, load } = props.backups;
const { busy, running } = props.runs;
const root = ref<HTMLElement | null>(null);
const asking = ref(false);
const choosing = ref(false);
// Loaded on first open, and then kept.
const chosen = ref(false);

const waits = (what: string) => busy.value !== null && busy.value !== what;
// The id of the line that says why a button here is off.
const why = (off: boolean) => (off && (running.value || reading.value) ? "backup-files-state" : undefined);

function choose(): void {
  chosen.value = true;
  choosing.value = true;
}

function download(archive: string): void {
  void props.runs.run(`download ${archive}`, async () => {
    save(await getOutput(archive), archive, document, URL);
    return null;
  }, "file");
}

// Before the new list is drawn: a row that goes takes the focus in it.
watch(found, async () => {
  const held = root.value?.contains(document.activeElement);
  await nextTick();
  if (held && document.activeElement === document.body) root.value?.querySelector<HTMLElement>("[data-backup-restore-file]")?.focus();
  // It may be below the button that made it, out of view.
  root.value?.querySelector("[data-backup][data-new]")?.scrollIntoView({ block: "nearest" });
});
</script>

<template>
  <section ref="root" data-backups aria-labelledby="backup-files-title" class="flex shrink-0 flex-col gap-3" :aria-busy="reading || undefined">
    <header class="flex flex-wrap items-center gap-2">
      <h3 id="backup-files-title" class="font-semibold">Backup files</h3>
      <p id="backup-files-state" class="text-muted-foreground me-auto text-xs">{{ running ? WAIT : reading ? "Reading the backup files…" : "Copies you can keep somewhere else" }}</p>
      <Button data-backup-everything size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="busy === everything || undefined" :disabled="waits(everything) || name === null" :aria-describedby="busy === null && name === null && unread ? 'backup-files-unread' : why(waits(everything) || name === null)" @click="asking = busy === null">{{ busy === everything ? "Backing up…" : "Back up everything…" }}</Button>
      <Button data-backup-restore-file size="sm" variant="outline" :disabled="busy !== null" :aria-describedby="why(busy !== null)" @click="choose">Restore from a file…</Button>
    </header>
    <slot />
    <div v-if="unread" class="flex flex-wrap items-center gap-2">
      <p id="backup-files-unread" role="alert" class="text-destructive">{{ unread }}</p>
      <Button data-backups-again size="sm" variant="outline" @click="load">Try again</Button>
    </div>
    <template v-if="found">
      <p v-if="!found.backups.length" class="text-muted-foreground">No backup files yet.</p>
      <div v-else class="relative overflow-x-auto rounded-md border">
        <table class="w-full [&_td]:px-3 [&_td]:py-1.5 [&_th]:px-3 [&_th]:py-1.5 [&_th]:text-start">
          <thead class="bg-muted border-b text-xs">
            <tr>
              <th scope="col">File</th>
              <th scope="col">Made</th>
              <th scope="col">Holds</th>
              <th scope="col">Use it</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="entry in found.backups" :key="entry.archive" :data-backup="entry.archive" :data-new="entry.archive === made || undefined" class="data-new:bg-kept/40 border-b last:border-b-0">
              <td class="min-w-52 font-mono text-xs wrap-anywhere"><BackupName :name="entry.archive" /><span v-if="entry.archive === made" class="sr-only">, new</span></td>
              <td class="whitespace-nowrap tabular-nums">{{ whenOf(entry.made_at) }}</td>
              <!-- A damaged entry's name may match no real file, so nothing is asked for it. -->
              <td v-if="entry.problem !== null" colspan="2" class="text-destructive min-w-40">{{ entry.problem }}</td>
              <template v-else>
                <td class="min-w-40">{{ entry.holds }}</td>
                <td class="whitespace-nowrap">
                  <Button data-backup-download size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="busy === `download ${entry.archive}` || undefined" :disabled="waits(`download ${entry.archive}`)" :aria-describedby="why(waits(`download ${entry.archive}`))" @click="download(entry.archive)">Download</Button>
                  <Button data-backup-restore size="sm" variant="outline" class="ms-1" :disabled="waits(`restore ${entry.archive}`)" :aria-describedby="why(waits(`restore ${entry.archive}`))" @click="emit('restore', entry.archive)">Restore…</Button>
                </td>
              </template>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
    <BackUpEverything v-model:open="asking" @go="emit('all', $event)" />
    <RestoreFile v-if="chosen" v-model:open="choosing" :draft="draft" @uploaded="emit('uploaded', $event)" @stopped="load" />
  </section>
</template>
