<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import type { Body } from "@/api/authored";
import { listVersions } from "@/api/drafts";
import type { AuthoredResult } from "@/api/generated/api/authored";
import type { VersionEntry } from "@/api/generated/draft/dossier/versions";
import type { GatePayload } from "@/api/generated/draft/gate";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import type { ConfirmOptions } from "@/stores/confirm";
import { useShellStore } from "@/stores/shell";

import ChangeReport from "./ChangeReport.vue";
import { type Diffed, diffed } from "./diff";
import { aboutOf, folderOf, refOf, whenOf } from "./format";
import { useRuns } from "./runs";

const SNAPSHOT: ConfirmOptions = {
  action: "Take a snapshot",
  field: { name: "label", label: "Label", required: true },
  flag: { name: "new_revision", label: "Also start a new revision pass" },
  open: false,
};

// `changed` is a prop, not an emit: Vue drops an emit once the person has left the step, and a write may end after that.
const props = defineProps<{ draft: string; onChanged?: () => void }>();
const router = useRouter();
const shell = useShellStore();
const runs = useRuns();
const { busy, problem, run } = runs;
const root = ref<HTMLElement | null>(null);
const entries = ref<VersionEntry[] | null>(null);
const unread = ref("");
// The version the last write made, by its folder.
const made = ref<string | null>(null);
const done = ref("");
const notes = ref<string[]>([]);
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

const waits = (what: string) => busy.value !== null && busy.value !== what;

// Never taken from where the person moved it. The new row stands in for one the new list no longer holds.
async function focusBack(button: string): Promise<void> {
  await nextTick();
  const at = document.activeElement!;
  if (at !== document.body && !at.closest("[data-confirm-write]")) return;
  const found = root.value?.querySelector<HTMLElement>(button) ?? root.value?.querySelector<HTMLElement>("[data-new] [data-version-rollback]");
  found?.focus();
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

// The agent wrote or rolled back the draft while the step is shown.
async function reload(): Promise<void> {
  outdate();
  await load();
}
defineExpose({ reload });

async function reread(): Promise<void> {
  outdate();
  props.onChanged?.();
  await load();
}

// The core's words for a draft that does not pass; a passing one needs none.
function failing({ files, problem: why }: GatePayload): string[] {
  const file = files[0]!;
  return file.ok && !why ? [] : [why, file.said].filter((words) => words !== null);
}

async function write(what: string, button: string, route: string, body: Body, options: ConfirmOptions, names: "snapshot" | "saved_as"): Promise<void> {
  await run(what, async () => {
    // Emptied first, so the same words are said again.
    shell.said = "";
    let result: AuthoredResult | null;
    try {
      result = await confirmThen(route, { draft: props.draft, ...body }, options);
    } catch (error) {
      // A refused write may still have kept a version.
      done.value = "";
      notes.value = [];
      await reread();
      throw error;
    }
    if (!result) return null;
    const { payload, gate } = result;
    made.value = String(payload[names]);
    notes.value = [...(payload.notes as string[]), ...(gate ? failing(gate as GatePayload) : [])];
    done.value = `Done: ${options.action}`;
    shell.said = notes.value.length ? `${done.value}. ${notes.value.join(" ")}` : done.value;
    await reread();
    return result;
  });
  await focusBack(button);
}

const snapshot = () => write("snapshot", "[data-versions-snapshot]", "/api/draft/dossier/snapshot", {}, SNAPSHOT, "snapshot");

function rollBack(version: string): Promise<void> {
  return write(`rollback ${version}`, `[data-version="${version}"] [data-version-rollback]`, "/api/draft/dossier/rollback/force", { version }, { action: "Roll back", open: false }, "saved_as");
}

function declare(entry?: VersionEntry): void {
  void router.push({ query: { ...router.currentRoute.value.query, step: "declare-author", at: entry && folderOf(entry) } });
}
</script>

<template>
  <div ref="root" data-versions class="flex min-h-0 flex-col gap-3 overflow-y-auto text-sm" :aria-busy="busy !== null || undefined">
    <!-- The new row says it for the eye; these words are for a list that could not be read again, or what the core adds. -->
    <div v-if="done && (unread || notes.length)" data-versions-done>
      <p>{{ done }}</p>
      <p v-for="note in notes" :key="note">{{ note }}</p>
    </div>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <p v-if="unread" role="alert" class="text-destructive">{{ unread }}</p>
    <template v-if="entries">
      <div class="flex flex-wrap justify-end gap-2">
        <Button data-versions-snapshot size="sm" :disabled="waits('snapshot')" @click="snapshot">Take a snapshot…</Button>
        <Button data-versions-declare size="sm" variant="outline" @click="declare()">Declare author…</Button>
      </div>
      <ChangeReport v-if="report" :key="report.nth" :draft="draft" :entry="report.entry" :found="report.found" :runs="runs" @close="closeReport" />
      <h3 class="font-semibold">Versions in this project</h3>
      <p v-if="!entries.length" data-versions-none class="text-muted-foreground">No snapshots yet. Mark a revision, take a snapshot, or hand the draft to the agent.</p>
      <div v-else class="relative shrink-0 overflow-x-auto rounded-md border">
        <table class="w-full [&_td]:px-3 [&_td]:py-1.5 [&_th]:px-3 [&_th]:py-1.5">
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
            <tr v-for="entry in rows" :key="entry.path" :data-version="folderOf(entry)" :data-new="folderOf(entry) === made || undefined" class="data-new:bg-kept/40 border-b last:border-b-0">
              <td class="font-mono tabular-nums">{{ refOf(entry) }}<span v-if="folderOf(entry) === made" class="sr-only">, new</span></td>
              <td class="whitespace-nowrap tabular-nums">{{ whenOf(entry.taken_at) }}</td>
              <td class="whitespace-nowrap">{{ entry.taken_by }}</td>
              <td class="min-w-40">{{ aboutOf(entry) }}<span v-if="!entry.has_dossier" class="text-muted-foreground"> (no dossier)</span></td>
              <td class="whitespace-nowrap">
                <Button data-version-diff size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-disabled="busy === `diff ${folderOf(entry)}` || undefined" :disabled="waits(`diff ${folderOf(entry)}`)" @click="compare(entry)">Diff</Button>
                <Button v-if="entry.has_dossier" data-version-rollback size="sm" variant="outline" class="ms-1" :disabled="waits(`rollback ${folderOf(entry)}`)" @click="rollBack(folderOf(entry))">Roll back…</Button>
                <Button data-version-declare size="sm" variant="outline" class="ms-1" @click="declare(entry)">Declare author…</Button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>
