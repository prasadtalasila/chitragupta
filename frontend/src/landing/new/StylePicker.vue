<script setup lang="ts">
import { onMounted } from "vue";

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useLandingStore } from "@/stores/landing";
import PaperPicker from "@/style/PaperPicker.vue";

import type { StyleMode } from "./newDraft";
import { useForm } from "./useForm";

const form = useForm();
const landing = useLandingStore();

const MODES: readonly { id: StyleMode; label: string }[] = [
  { id: "papers", label: "Collections and papers" },
  { id: "draft", label: "Same as a draft" },
];

onMounted(() => void landing.ensure());

function styled() {
  return landing.dossiers.filter((entry) => entry.style !== null && entry.draft !== null);
}
</script>

<template>
  <div data-style-picker class="flex min-w-0 flex-col gap-3 sm:ps-6">
    <Tabs activation-mode="manual" :model-value="form.styleMode" @update:model-value="form.styleMode = $event as StyleMode">
      <TabsList aria-label="Where the example papers come from">
        <TabsTrigger v-for="mode in MODES" :key="mode.id" :value="mode.id">{{ mode.label }}</TabsTrigger>
      </TabsList>
    </Tabs>
    <PaperPicker v-if="form.styleMode === 'papers'" v-model="form.stylePicks" />
    <fieldset v-else class="flex flex-col gap-1 text-sm">
      <legend class="sr-only">Same as a draft</legend>
      <p v-if="!styled().length" class="text-muted-foreground">No draft has a learnt style yet.</p>
      <label v-for="entry in styled()" :key="entry.name" class="flex items-center gap-2">
        <input v-model="form.styleDraft" type="radio" name="style-draft" :value="entry.draft">
        <span class="flex-1 font-mono text-xs">{{ entry.draft }}</span>
        <span class="text-muted-foreground text-xs">{{ entry.style }}</span>
      </label>
      <p class="text-muted-foreground text-xs">Lists drafts whose dossier has a style.md. Re-measures the papers named in that draft's style.md, so the style is current, not a stale copy.</p>
    </fieldset>
  </div>
</template>
