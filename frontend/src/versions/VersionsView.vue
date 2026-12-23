<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { listVersions } from "@/api/drafts";
import type { VersionEntry } from "@/api/generated/draft/dossier/versions";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";

import { aboutOf, folderOf, isAgentRun, listed, refOf, setShowsAgentRuns, showsAgentRuns, whenOf } from "./format";

const props = defineProps<{ draft: string }>();
const router = useRouter();
const entries = ref<VersionEntry[] | null>(null);
const problem = ref("");

// Read only under `v-else-if="entries"`, once the list has come.
const hidden = computed(() => entries.value!.filter(isAgentRun).length);
const rows = computed(() => listed(entries.value!, props.draft).reverse());
const showing = computed({
  get: () => showsAgentRuns(props.draft),
  set: (value: boolean) => setShowsAgentRuns(props.draft, value),
});

onMounted(async () => {
  try {
    entries.value = (await listVersions(props.draft)).dossier_versions;
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? "The server is not answering.";
  }
});

function open(step: string, field: string, entry?: VersionEntry): void {
  void router.push({ query: { ...router.currentRoute.value.query, step, [field]: entry && folderOf(entry) } });
}
</script>

<template>
  <div data-versions class="flex min-h-0 flex-col gap-3 overflow-y-auto text-sm">
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <template v-else-if="entries">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <label class="flex items-center gap-2">
          <input v-model="showing" data-versions-show type="checkbox" class="size-4" />
          Show agent-run checkpoints
          <span data-versions-hidden class="bg-muted rounded-full border px-2 text-xs tabular-nums">{{ hidden }}</span>
        </label>
        <Button data-versions-declare size="sm" variant="outline" @click="open('declare-author', 'at')">Declare author…</Button>
      </div>
      <p v-if="!entries.length" data-versions-none class="text-muted-foreground">No snapshots yet. Mark a revision, take a snapshot, or hand the draft to the agent.</p>
      <div v-else class="overflow-x-auto rounded-md border">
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
            <tr v-for="entry in rows" :key="entry.path" data-version :data-agent-run="isAgentRun(entry) || undefined" class="border-b last:border-b-0" :class="isAgentRun(entry) ? 'bg-muted/50 text-muted-foreground' : ''">
              <td class="font-mono tabular-nums">{{ refOf(entry) }}</td>
              <td class="whitespace-nowrap tabular-nums">{{ whenOf(entry.taken_at) }}</td>
              <td class="whitespace-nowrap">{{ entry.taken_by }}</td>
              <td>{{ aboutOf(entry) }}<span v-if="!entry.has_dossier" class="text-muted-foreground"> (no dossier)</span></td>
              <td class="whitespace-nowrap">
                <Button data-version-diff size="sm" variant="outline" @click="open('reviewer-copy', 'against', entry)">Diff</Button>
                <Button v-if="entry.has_dossier" data-version-rollback size="sm" variant="outline" class="ms-1" @click="open('rollback', 'version', entry)">Roll back…</Button>
                <Button data-version-declare size="sm" variant="outline" class="ms-1" @click="open('declare-author', 'at', entry)">Declare author…</Button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="hidden && !showing" data-versions-note class="text-muted-foreground text-xs">
        {{ hidden }} agent-run checkpoints hidden.
      </p>
    </template>
  </div>
</template>
