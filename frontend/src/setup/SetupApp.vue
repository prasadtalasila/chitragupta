<script setup lang="ts">
import { ConfigProvider } from "reka-ui";
import { computed, onMounted, ref, shallowRef } from "vue";

import { getPayload, postJson } from "@/api/client";
import type { SetupState } from "@/api/generated/api/setup";
import validateState from "@/api/generated/api/setup.validate.js";
import type { SetupDoctor } from "@/api/generated/api/setup-doctor";
import validateDoctor from "@/api/generated/api/setup-doctor.validate.js";
import type { SetupReview } from "@/api/generated/api/setup-review";
import validateReview from "@/api/generated/api/setup-review.validate.js";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { cspNonce } from "@/lib/nonce";

import InstallationTab from "./InstallationTab.vue";
import SettingField from "./SettingField.vue";
import SetupHelp from "./SetupHelp.vue";

const nonce = cspNonce(document);
const state = shallowRef<SetupState | null>(null);
const edits = ref<Record<string, string>>({});
// The server's word on the current edits; null once they change.
const review = shallowRef<SetupReview | null>(null);
// What the file already holds wrong, shown before anything is edited.
const errors = ref<Record<string, string>>({});
const tab = ref<"guided" | "advanced" | "installation">("guided");
const checks = shallowRef<SetupDoctor["checks"] | null>(null);
const problem = ref("");
const saved = ref(false);

// What the installation cannot use is left out; a save keeps what the file holds for it.
const usable = computed(() => state.value!.settings.filter((row) => !row.requires));
const hidden = computed(() => usable.value.length < state.value!.settings.length);
const groups = computed(() => {
  const rows = usable.value;
  if (tab.value === "guided") return [{ table: "", rows: rows.filter((row) => row.guided) }];
  return [...new Set(rows.map((row) => row.table))].map((table) => ({ table, rows: rows.filter((row) => row.table === table) }));
});
const count = computed(() => Object.keys(edits.value).length);
const savable = computed(() => !!review.value?.changes.length && !Object.keys(review.value.errors).length);

async function guarded(work: () => Promise<void>): Promise<void> {
  problem.value = "";
  try {
    await work();
  } catch (error) {
    problem.value = (error as Error).message;
  }
}

async function check(): Promise<SetupReview> {
  const answer = (await postJson("/api/setup/review", { edits: edits.value }, validateReview))!;
  errors.value = answer.errors;
  return answer;
}

onMounted(() =>
  guarded(async () => {
    state.value = await getPayload("/api/setup", validateState);
    await check();
  }),
);

function change(row: SetupState["settings"][number], value: string): void {
  const next = { ...edits.value, [row.name]: value };
  if (value === row.value) delete next[row.name];
  edits.value = next;
  review.value = null;
}

const readChecks = () => guarded(async () => void (checks.value = (await getPayload("/api/setup/doctor", validateDoctor)).checks));
const askReview = () => guarded(async () => void (review.value = await check()));
const save = () =>
  guarded(async () => {
    await postJson("/api/setup/save", { edits: edits.value, stamp: state.value!.stamp }, validateReview);
    saved.value = true;
  });
</script>

<template>
  <ConfigProvider :nonce="nonce">
    <main class="bg-background text-foreground mx-auto max-w-3xl space-y-4 p-4">
      <header class="flex items-center justify-between gap-4">
        <span class="text-lg font-bold">Chitragupta</span>
        <SetupHelp />
      </header>
      <h1 class="text-xl font-semibold">Project setup</h1>
      <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
      <p v-if="saved">Saved config.toml. Setup has shut down, and you can close this page.</p>
      <template v-else-if="state">
        <div role="group" aria-label="Settings shown" class="flex gap-1 border-b pb-3">
          <ToggleButton :pressed="tab === 'guided'" @click="tab = 'guided'">Guided</ToggleButton>
          <ToggleButton :pressed="tab === 'advanced'" @click="tab = 'advanced'">Advanced</ToggleButton>
          <ToggleButton :pressed="tab === 'installation'" @click="tab = 'installation'">Installation</ToggleButton>
        </div>
        <InstallationTab v-if="tab === 'installation'" :checks="checks" @read="readChecks" />
        <template v-else>
        <p v-if="hidden" class="bg-muted rounded-lg px-3 py-2 text-sm">Some settings are not shown because what they need is not installed. See Installation.</p>
        <p v-if="errors['config.toml']" class="text-destructive text-sm">{{ errors["config.toml"] }}</p>
        <component :is="group.table ? 'details' : 'div'" v-for="group in groups" :key="group.table" class="bg-card rounded-lg border px-4">
          <summary v-if="group.table" class="cursor-pointer py-2 font-semibold">[{{ group.table }}]</summary>
          <SettingField v-for="row in group.rows" :key="row.name" :row="row" :value="edits[row.name] ?? row.value" :error="errors[row.name]" :label="group.table ? row.key : row.name" @update="change(row, $event)" />
        </component>
        <section v-if="review" aria-label="Review" class="bg-card space-y-2 rounded-lg border p-4">
          <p v-if="!review.changes.length">Nothing to save.</p>
          <table v-else class="w-full text-left text-sm">
            <thead>
              <tr><th>Setting</th><th>Old</th><th>New</th></tr>
            </thead>
            <tbody>
              <tr v-for="row in review.changes" :key="row.name" class="border-t break-all">
                <td>{{ row.name }}</td>
                <td>{{ row.old || "unset" }}</td>
                <td>{{ row.new || "unset" }}</td>
              </tr>
            </tbody>
          </table>
          <p v-for="warning in review.warnings" :key="warning" class="text-sm">Warning: {{ warning }}</p>
        </section>
        <footer class="flex flex-wrap items-center justify-end gap-2">
          <span class="text-muted-foreground me-auto text-sm">{{ count }} unsaved. Saving rewrites config.toml without your comments.</span>
          <Button variant="outline" :disabled="!count" @click="askReview">Review changes</Button>
          <Button :disabled="!savable" @click="save">Save</Button>
        </footer>
        </template>
      </template>
    </main>
  </ConfigProvider>
</template>
