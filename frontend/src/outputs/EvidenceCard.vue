<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import type { EvidenceFiles, RenderedFile } from "@/api/generated/api/rendered-files";
import ChoiceMenu from "@/components/ChoiceMenu.vue";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { draftUrl, keyOf } from "@/lib/draftUrls";
import { useLandingStore } from "@/stores/landing";

import { LABELS, nameOf, VIEWABLE } from "./files";
import { clock, sizeOf } from "./stamps";

const props = defineProps<{ draft: string; evidence: EvidenceFiles; making: boolean; problem: string; viewing: string | null; busy: string | null }>();
const emit = defineEmits<{ make: [format: string]; view: [file: RenderedFile]; download: [file: RenderedFile] }>();

const FORMATS = Object.entries(LABELS).map(([id, label]) => ({ id, label }));
const landing = useLandingStore();
const present = computed(() => props.evidence.files.filter((file) => file.path));
const folded = computed(() => !props.evidence.genre_emits);
const link = computed(() => {
  const key = keyOf(props.draft, landing.dossiers);
  return key && draftUrl(key, "dossier", "evidence.md");
});
const makeLabel = computed(() => (props.making ? "Making it…" : present.value.length ? "Make it again" : "Make it"));

function counted(count: number, one: string): string {
  return `${count} ${one}${count === 1 ? "" : "s"}`;
}
</script>

<template>
  <component :is="folded ? 'details' : 'section'" data-evidence aria-label="Evidence for reviewers" class="rounded-md border p-3 text-sm">
    <component :is="folded ? 'summary' : 'h2'" class="font-semibold" :class="folded && '-m-3 cursor-pointer p-3'">Evidence for reviewers<span v-if="folded" class="text-muted-foreground font-normal">{{ " · not usual for this kind of draft" }}</span></component>
    <div class="flex flex-col gap-2 pt-1">
      <p>Lists each cited paper you kept exact words from, with those words. Give it to a supervisor or examiner who wants to check your sources. It holds copyrighted wording, so do not publish it.</p>
      <p v-if="evidence.problem" data-evidence-problem role="alert" class="text-destructive break-words whitespace-pre-line">{{ evidence.problem }}</p>
      <p v-else-if="!evidence.quotes" data-evidence-none class="text-muted-foreground">
        Nothing is quoted yet from the papers this draft cites: add a <code class="text-xs">quote:</code> line under a paper in <RouterLink v-if="link" :to="link" class="text-foreground underline underline-offset-2">evidence.md</RouterLink><template v-else>evidence.md</template>.
      </p>
      <template v-if="evidence.problem || evidence.quotes">
        <p v-if="present.some((file) => file.stale)" data-evidence-old class="text-amber-800 dark:text-amber-300">Out of date: the draft, its kept evidence or its sections changed after this file was made.</p>
        <div v-if="!evidence.problem" class="flex flex-wrap items-center gap-2">
          <p data-evidence-count class="text-muted-foreground flex-1">{{ counted(evidence.papers, "paper") }}, {{ counted(evidence.quotes, "quote") }}</p>
          <ChoiceMenu data-evidence-make :label="makeLabel" :choices="FORMATS" name="Format of the evidence file" :busy="making" variant="outline" @choose="emit('make', $event)" />
        </div>
        <ul v-if="present.length" aria-label="Evidence files" class="flex flex-col gap-2">
          <li v-for="file in present" :key="file.format" :data-evidence-file="file.format" class="flex flex-wrap items-center gap-2 border-t pt-2">
            <p class="text-muted-foreground min-w-48 flex-1 font-mono text-xs break-all">{{ nameOf(file.path!) }} · {{ sizeOf(file.size!) }} · {{ clock(file.modified!, new Date()) }}</p>
            <div class="flex gap-2">
              <ToggleButton v-if="VIEWABLE.includes(file.format)" :aria-label="`View ${nameOf(file.path!)}`" :pressed="viewing === file.path" @click="emit('view', file)">View</ToggleButton>
              <Button size="sm" variant="outline" :aria-label="`Download ${nameOf(file.path!)}`" :aria-busy="busy === file.path || undefined" @click="emit('download', file)">Download</Button>
            </div>
          </li>
        </ul>
        <p v-if="problem" role="alert" class="text-destructive break-words whitespace-pre-line">{{ problem }}</p>
      </template>
    </div>
  </component>
</template>
