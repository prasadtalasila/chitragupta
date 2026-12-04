<script setup lang="ts">
import { computed, reactive, ref } from "vue";

import { Button } from "@/components/ui/button";
import { type Destructive, syncBody, syncCommand } from "@/jobs/options";
import { useJobsStore } from "@/stores/jobs";

import ConfirmDestructive from "./ConfirmDestructive.vue";

const jobs = useJobsStore();
const form = reactive({ reparse: false, removeStale: false });
const asking = ref<Destructive[]>([]);
const confirming = ref(false);
const command = computed(() => syncCommand(form));

function start(confirmed: readonly Destructive[] = []): void {
  const choice = syncBody(form, confirmed);
  if ("needsConfirmation" in choice) {
    asking.value = choice.needsConfirmation;
    confirming.value = true;
    return;
  }
  void jobs.start("corpus sync", choice.body);
}
</script>

<template>
  <section aria-labelledby="job-sync" data-sync-form class="space-y-2">
    <h3 id="job-sync" class="font-semibold">Sync</h3>
    <label class="flex items-center gap-2"><input v-model="form.reparse" type="checkbox" name="reparse" />Re-parse every PDF</label>
    <label class="flex items-center gap-2"><input v-model="form.removeStale" type="checkbox" name="remove_stale" />Remove papers no longer in the bibliography</label>
    <p class="text-muted-foreground font-mono text-xs" data-command>{{ command }}</p>
    <Button size="sm" :disabled="jobs.starting" @click="start()">Start</Button>
    <ConfirmDestructive v-model:open="confirming" :options="asking" :stale="jobs.lastStale" @confirm="start(asking)" />
  </section>
</template>
