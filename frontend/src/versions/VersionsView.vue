<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { Body } from "@/api/authored";
import { listVersions } from "@/api/drafts";
import type { AuthoredResult } from "@/api/generated/api/authored";
import type { VersionEntry } from "@/api/generated/draft/dossier/versions";
import type { DossierExportPayload } from "@/api/generated/draft/dossier/export";
import { postWrite } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { nameOf } from "@/outputs/files";
import { writeView } from "@/runs/specs";
import type { ConfirmOptions } from "@/stores/confirm";
import { logged } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { useBackups } from "./backups";
import BackupFiles from "./BackupFiles.vue";
import ChangeReport from "./ChangeReport.vue";
import { type Diffed, diffed } from "./diff";
import { aboutOf, folderOf, refOf, whenOf } from "./format";
import { wordsOf } from "./outcome";
import RunOutcome from "./RunOutcome.vue";
import { ofFiles, useRuns, WAIT } from "./runs";

const EVERYTHING = "back up everything";
const EXPORT = "/api/draft/dossier/export";
const NO_LIST = "Back up… needs the list of backup files, which could not be read.";
const LIST_WAITS = "Back up… waits for the list of backup files, which is being read.";
const FROM_FILE = "[data-backup-restore-file]";
const RESTORE = "/api/draft/dossier/restore/force";
const SNAPSHOT: ConfirmOptions = {
  action: "Take a snapshot",
  field: { name: "label", label: "Label", required: true },
  flag: { name: "new_revision", label: "Also start a new revision pass" },
  open: false,
  early: true,
};

// `changed` is a prop, not an emit: Vue drops an emit once the person has left the step, and a write may end after that.
const props = defineProps<{ draft: string; onChanged?: () => void }>();
const route = useRoute();
const router = useRouter();
const shell = useShellStore();
const runs = useRuns();
const { busy, running, problem, last, run } = runs;
const backups = useBackups(props.draft);
const root = ref<HTMLElement | null>(null);
const entries = ref<VersionEntry[] | null>(null);
const unread = ref("");
// The version the last write made, by its folder or, after a restore, its label.
const made = ref<string | null>(null);
const done = ref("");
const notes = ref<string[]>([]);
// The run they are about.
const doneOf = ref("");
const report = ref<{ entry: VersionEntry; found: Diffed; nth: number } | null>(null);
// Counts what may have changed the draft or its versions: an open report is then out of date.
let changes = 0;
let compared = 0;

// Read only under `v-if="entries"`, once the list has come.
const rows = computed(() => [...entries.value!].reverse());

async function load(): Promise<void> {
  try {
    entries.value = (await listVersions(props.draft)).dossier_versions;
    unread.value = "";
  } catch (error) {
    unread.value = writeProblem(error);
  }
}
onMounted(load);
onMounted(backups.load);

const isNew = (entry: VersionEntry) => made.value !== null && [folderOf(entry), entry.label].includes(made.value);
const waits = (what: string) => busy.value !== null && busy.value !== what;
const noList = computed(() => backups.name.value === null && backups.unread.value !== "");
const whyText = computed(() => (running.value ? WAIT : busy.value !== null ? null : noList.value ? NO_LIST : backups.name.value === null ? LIST_WAITS : null));
// The id of the line that says why a button is off.
const why = (what: string) => (running.value && waits(what) ? "versions-why" : undefined);
const whyNoBackup = (what: string) => (why(what) || (busy.value === null && backups.name.value === null) ? "versions-why" : undefined);

// Never taken from where the person moved it. The new row stands in for one the new list no longer holds.
async function focusBack(button: string, instead = "[data-new] [data-version-rollback]"): Promise<void> {
  await nextTick();
  const at = document.activeElement!;
  if (at !== document.body && !at.closest("[data-confirm-write]")) return;
  const found = root.value?.querySelector<HTMLElement>(button) ?? root.value?.querySelector<HTMLElement>(instead);
  // The outcome has just been scrolled into view.
  found?.focus({ preventScroll: true });
}

async function closeReport(): Promise<void> {
  const version = folderOf(report.value!.entry);
  report.value = null;
  await nextTick();
  root.value?.querySelector<HTMLElement>(`[data-version="${version}"] [data-version-diff]`)?.focus();
}

function outdate(): void {
  changes += 1;
  if (root.value?.querySelector("[data-change-report]")?.contains(document.activeElement)) void closeReport();
  else report.value = null;
}

async function compare(entry: VersionEntry): Promise<void> {
  if (busy.value !== null) return;
  report.value = await run(`diff ${folderOf(entry)}`, async () => {
    for (;;) {
      const before = changes;
      const found = await diffed(props.draft, folderOf(entry));
      // No root: the person left the step, so nothing will show it.
      if (before === changes || !root.value) return { entry, found, nth: ++compared };
    }
  }, "file");
}

// A link that promises the changes since the last version: used once, so a reload does not run it again.
watch(
  () => route.query.diff === "latest" && entries.value !== null && busy.value === null,
  async (asked) => {
    if (!asked) return;
    await router.replace({ query: { ...route.query, diff: undefined } });
    if (rows.value.length) void compare(rows.value[0]!);
  },
);

// The agent wrote or rolled back the draft while the step is shown.
async function reload(): Promise<void> {
  outdate();
  await load();
}
defineExpose({ reload });

async function reread(route: string): Promise<void> {
  outdate();
  // Not waited for: the list may take a while, and the page's other writes need not.
  if (route === RESTORE) void backups.load();
  props.onChanged?.();
  await load();
}

// The new row says it for the eye; these words are for a list that could not be read again, or what the core adds.
const words = computed(() => (unread.value || backups.unread.value || notes.value.length ? [done.value, ...notes.value].filter(Boolean) : []));

function outcome(files: boolean) {
  return { problem: ofFiles(last.value) === files ? problem.value : "", words: ofFiles(doneOf.value) === files ? words.value : [] };
}

// `what` is empty where nothing was made: the core's words say so.
function tell(what: string, added: string[]): void {
  notes.value = added;
  doneOf.value = last.value;
  done.value = what;
  shell.said = [what && added.length ? `${what}.` : what, ...added].filter(Boolean).join(" ");
}

async function write(what: string, button: string, route: string, body: Body, options: ConfirmOptions, kept: (result: AuthoredResult) => unknown, instead?: string): Promise<void> {
  await run(what, async () => {
    // Emptied first, so the same words are said again.
    shell.said = "";
    let result: AuthoredResult | null;
    try {
      result = await confirmThen(route, body, { ...options, by: runs.own });
    } catch (error) {
      // A refused write may still have kept a version.
      done.value = "";
      notes.value = [];
      await reread(route);
      throw error;
    }
    if (!result) return null;
    made.value = kept(result) as string | null;
    const { taken, said } = result.payload;
    if (taken === false) tell("", [said as string, ...wordsOf(result)]);
    else tell(`Done: ${options.action}`, wordsOf(result));
    await reread(route);
    return result;
  });
  await focusBack(button, instead);
}

const snapshot = () => write("snapshot", "[data-versions-snapshot]", "/api/draft/dossier/snapshot", { draft: props.draft }, SNAPSHOT, ({ payload }) => (payload.taken ? payload.snapshot : null));

function rollBack(version: string): Promise<void> {
  return write(`rollback ${version}`, `[data-version="${version}"] [data-version-rollback]`, "/api/draft/dossier/rollback/force", { draft: props.draft, version }, { action: "Roll back", open: false }, ({ payload }) => payload.saved_as);
}

// As a CSS string: a file name may hold a quote.
function restore(archive: string, button = `[data-backup=${JSON.stringify(archive)}] [data-backup-restore]`): Promise<void> {
  return write(`restore ${archive}`, button, RESTORE, { archive }, { action: "Restore", open: false }, ({ snapshot: label }) => label, FROM_FILE);
}

function uploaded(archive: string): void {
  backups.made.value = archive;
  void backups.load();
  void restore(archive, FROM_FILE);
}

async function backUp(what: string, button: string, body: Body): Promise<void> {
  await run(what, async () => {
    done.value = "";
    notes.value = [];
    shell.said = "Backing up…";
    try {
      const view = writeView(EXPORT);
      const payload = (await logged(view.leaf, postWrite(view, { names: [backups.name.value], ...body }), { open: false })) as unknown as DossierExportPayload;
      backups.made.value = nameOf(payload.archive);
      tell("Done: Back up", payload.notes);
      void backups.load();
    } catch (error) {
      shell.said = "";
      throw error;
    }
    return null;
  });
  await focusBack(button);
}

function backUpVersion(version: string): Promise<void> {
  return backUp(`back up ${version}`, `[data-version="${version}"] [data-version-backup]`, { at: version });
}

function backUpEverything(rendered: boolean): Promise<void> {
  return backUp(EVERYTHING, "[data-backup-everything]", rendered ? { with_rendered: true } : {});
}
</script>

<template>
  <div ref="root" data-versions class="flex min-h-0 flex-col gap-3 overflow-y-auto text-sm" :aria-busy="running || undefined">
    <RunOutcome v-bind="outcome(false)" />
    <p v-if="unread" role="alert" class="text-destructive">{{ unread }}</p>
    <template v-if="entries">
      <div class="flex items-center justify-end gap-2">
        <p v-if="whyText" id="versions-why" class="text-muted-foreground me-auto text-xs">{{ whyText }}</p>
        <Button data-versions-snapshot size="sm" :disabled="waits('snapshot')" :aria-describedby="why('snapshot')" @click="snapshot">Take a snapshot…</Button>
      </div>
      <ChangeReport v-if="report" :key="report.nth" :draft="draft" :entry="report.entry" :found="report.found" :runs="runs" @close="closeReport" />
      <h3 class="font-semibold">Versions in this project</h3>
      <p v-if="!entries.length" data-versions-none class="text-muted-foreground">No snapshots yet. Take a snapshot, or hand the draft to the agent.</p>
      <div v-else class="relative shrink-0 overflow-x-auto rounded-md border">
        <table class="w-full [&_td]:px-2 [&_td]:py-1.5 [&_th]:px-2 [&_th]:py-1.5 [&_td_button]:px-2">
          <thead class="bg-muted border-b text-start text-xs">
            <tr>
              <th scope="col" class="text-start">#</th>
              <th scope="col" class="text-start">When</th>
              <th scope="col" class="text-start">Taken by</th>
              <th scope="col" class="text-start">About</th>
              <th scope="col" class="text-start">Use it</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="entry in rows" :key="entry.path" :data-version="folderOf(entry)" :data-new="isNew(entry) || undefined" class="data-new:bg-kept/40 border-b last:border-b-0">
              <td class="font-mono tabular-nums">{{ refOf(entry) }}<span v-if="isNew(entry)" class="sr-only">, new</span></td>
              <td class="whitespace-nowrap tabular-nums">{{ whenOf(entry.taken_at) }}</td>
              <td>{{ entry.taken_by }}</td>
              <td class="min-w-28">{{ aboutOf(entry) }}<span v-if="!entry.has_dossier" class="text-muted-foreground"> (no dossier)</span></td>
              <td class="whitespace-nowrap">
                <Button data-version-diff size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="busy === `diff ${folderOf(entry)}` || undefined" :disabled="waits(`diff ${folderOf(entry)}`)" :aria-describedby="why(`diff ${folderOf(entry)}`)" @click="compare(entry)">Diff</Button>
                <Button v-if="entry.has_dossier" data-version-rollback size="sm" variant="outline" class="ms-1" :disabled="waits(`rollback ${folderOf(entry)}`)" :aria-describedby="why(`rollback ${folderOf(entry)}`)" @click="rollBack(folderOf(entry))">Roll back…</Button>
                <Button v-if="entry.has_dossier" data-version-backup size="sm" variant="outline" class="ms-1 aria-disabled:opacity-50" :aria-disabled="busy === `back up ${folderOf(entry)}` || undefined" :disabled="waits(`back up ${folderOf(entry)}`) || backups.name.value === null" :aria-describedby="whyNoBackup(`back up ${folderOf(entry)}`)" @click="backUpVersion(folderOf(entry))">{{ busy === `back up ${folderOf(entry)}` ? "Backing up…" : "Back up…" }}</Button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
    <BackupFiles v-if="entries || unread" :draft="draft" :backups="backups" :runs="runs" :everything="EVERYTHING" @all="backUpEverything" @restore="restore" @uploaded="uploaded">
      <RunOutcome v-bind="outcome(true)" />
    </BackupFiles>
  </div>
</template>
