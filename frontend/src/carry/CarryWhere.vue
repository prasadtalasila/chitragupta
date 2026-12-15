<script setup lang="ts">
import { computed } from "vue";

import type { CarryTarget, CarryTargets } from "@/api/generated/api/carry-targets";
import { nameOf, unsaved } from "./labels";

const props = defineProps<{ source: string; targets: CarryTargets; moveBlocked: string | null }>();
const move = defineModel<boolean>("move", { required: true });
const target = defineModel<string | null>("target", { required: true });
const position = defineModel<string>("position", { required: true });

const UNSAVED = "Save first: it has unsaved changes in the editor.";

function folderOf(path: string): string {
  return path.slice(0, path.lastIndexOf("/"));
}

const chosen = computed<CarryTarget | null>(() => props.targets.targets.find((found) => found.draft === target.value) ?? null);
// A heading the target repeats names no one place to the core, so no gap goes by it.
const gaps = computed(() => {
  const headings = chosen.value!.headings;
  return headings.map((heading, index) => ({ heading, index, gap: index > 0, twice: headings.indexOf(heading) !== headings.lastIndexOf(heading) }));
});
</script>

<template>
  <div class="flex flex-col gap-4 text-sm">
    <fieldset class="flex flex-wrap gap-x-6 gap-y-1">
      <legend class="sr-only">Copy or move</legend>
      <label class="flex items-center gap-2"><input v-model="move" type="radio" name="carry-kind" :value="false" data-kind="copy" /><b>Copy</b><span class="text-muted-foreground">(stays in {{ nameOf(source) }})</span></label>
      <label class="flex items-center gap-2" :class="moveBlocked && 'opacity-60'">
        <input v-model="move" type="radio" name="carry-kind" :value="true" data-kind="move" :disabled="moveBlocked !== null" :aria-describedby="moveBlocked ? 'carry-move-blocked' : undefined" /><b>Move</b
        ><span class="text-muted-foreground">(removed from {{ nameOf(source) }})</span>
      </label>
      <p v-if="moveBlocked" id="carry-move-blocked" class="text-muted-foreground w-full text-xs">Move: {{ moveBlocked }}</p>
    </fieldset>
    <fieldset class="flex flex-col gap-1">
      <legend class="text-muted-foreground mb-1 text-xs font-semibold tracking-wide uppercase">Target draft · Markdown drafts that have a dossier</legend>
      <div class="flex flex-col rounded-md border p-1">
        <label v-for="found in targets.targets" :key="found.draft" data-target-row :class="['flex flex-wrap items-center gap-2 rounded px-2 py-1.5', target === found.draft && 'bg-muted', unsaved(found.draft) && 'opacity-60']">
          <input v-model="target" type="radio" name="carry-target" :value="found.draft" :disabled="unsaved(found.draft)" />
          <span class="font-medium break-all">{{ found.draft.replace(/^content\/drafts\//, "") }}</span> <span v-if="found.genre" class="rounded-full border px-2 text-xs">{{ found.genre }}</span> <span v-if="found.language" class="rounded-full border px-2 text-xs">{{ found.language }}</span> <span v-if="unsaved(found.draft)" class="text-muted-foreground text-xs">{{ UNSAVED }}</span> <span v-else-if="folderOf(found.draft) === folderOf(source)" class="text-muted-foreground text-xs">shares figures/ with {{ nameOf(source) }}</span>
        </label>
        <label v-for="found in targets.ineligible" :key="found.draft" data-target-row data-ineligible class="text-muted-foreground flex flex-wrap items-center gap-2 px-2 py-1.5">
          <input type="radio" name="carry-target" disabled />
          <span class="break-all">{{ found.draft.replace(/^content\/drafts\//, "") }}</span> <span class="text-xs">— {{ found.reason }}</span>
        </label>
      </div>
    </fieldset>
    <fieldset v-if="chosen" class="flex flex-col gap-1">
      <legend class="text-muted-foreground mb-1 text-xs font-semibold tracking-wide uppercase">Position in {{ nameOf(chosen.draft) }}</legend>
      <div class="flex flex-col gap-0.5 rounded-md border p-3">
        <template v-for="row in gaps" :key="row.index">
          <label v-if="row.gap" data-gap :class="['flex items-center gap-2 text-xs', position === `before:${row.heading}` ? 'text-kept-foreground font-semibold' : 'text-muted-foreground']">
            <input v-model="position" type="radio" name="carry-position" :value="row.twice ? `twice:${row.index}` : `before:${row.heading}`" :disabled="row.twice" />insert here, before “{{ row.heading }}”<span v-if="row.twice">&#32;(the target has more than one “{{ row.heading }}”)</span>
          </label>
          <span class="text-muted-foreground">{{ row.heading }}</span>
        </template>
        <label data-gap :class="['flex items-center gap-2 text-xs', position === 'end' ? 'text-kept-foreground font-semibold' : 'text-muted-foreground']">
          <input v-model="position" type="radio" name="carry-position" value="end" />at the end
        </label>
        <label v-for="found in chosen.unwritten" :key="found.heading" data-gap data-unwritten :class="['flex items-center gap-2 text-xs', position === `outline:${found.heading}` ? 'text-kept-foreground font-semibold' : 'text-muted-foreground']">
          <input v-model="position" type="radio" name="carry-position" :value="`outline:${found.heading}`" />where outline.md declares “{{ found.heading }}”, not written yet
        </label>
        <p class="text-muted-foreground mt-2 text-xs">A gap between headings puts the text there; a gap inside a section puts it inside that section.</p>
      </div>
    </fieldset>
  </div>
</template>
