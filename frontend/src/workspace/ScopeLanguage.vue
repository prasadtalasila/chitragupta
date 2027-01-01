<script setup lang="ts">
import { computed } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { confirmThen } from "@/authored/confirm";
import { SAVE_FIRST } from "@/carry/labels";
import { LANGUAGES } from "@/lib/languages";

import { useScopeChoice } from "./useScopeChoice";

const props = defineProps<{ draft: string; entry: StepsEntry; dirty: boolean }>();

// Empty is Not set.
const { held, shown, problem, change } = useScopeChoice({
  draft: () => props.draft,
  entry: () => props.entry,
  recorded: (entry) => entry.language ?? "",
  write: async (language) => ((await confirmThen("/api/draft/dossier/set-language", { draft: props.draft, language }, { action: "Set the language", open: false })) ? language : null),
});
const unlisted = computed(() => !LANGUAGES.some((one) => one.tag === held.value));
</script>

<template>
  <div data-scope-language class="flex min-w-0 flex-col gap-1 text-sm">
    <label class="flex min-w-0 items-center gap-2">
      <span class="shrink-0">Language</span>
      <select data-scope-language-pick :value="shown" :disabled="dirty" :aria-describedby="dirty ? 'language-waits' : undefined" class="border-input bg-background h-9 min-w-0 rounded-md border px-2 disabled:opacity-50" @change="change">
        <option v-if="unlisted" :value="held">{{ held || "Not set" }}</option>
        <option v-for="one in LANGUAGES" :key="one.tag" :value="one.tag">{{ one.label }}</option>
      </select>
    </label>
    <span v-if="dirty" id="language-waits" class="text-muted-foreground w-0 min-w-full text-xs">{{ SAVE_FIRST }}</span>
    <p v-if="problem" role="alert" class="text-destructive w-0 min-w-full">{{ problem }}</p>
  </div>
</template>
