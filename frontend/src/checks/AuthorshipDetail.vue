<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { useRoute } from "vue-router";

import type { Payload } from "@/api/commands";
import type { CheckAuthor } from "@/api/generated/review/results";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { useShellWidth } from "@/composables/useShellWidth";
import RunsView from "@/runs/RunsView.vue";
import { wordsOf } from "@/versions/outcome";
import type { Run } from "@/workspace/catalogue";

const DECLARE: Run = "POST /api/draft/dossier/declare-author";
const COUNTS = [["words", "Words"], ["equations", "Equations"], ["code", "Code"], ["figures", "Figures"], ["kept", "Kept"]] as const;

// The width from which the seven columns have room at the page's own size.
const ROOMY = 480;

// `refile` files the report again and answers null when it could not start; `waits`: another run is going.
const props = defineProps<{ draft: string; authors: readonly CheckAuthor[] | null; modified: string | null; waits: boolean; refile: () => Promise<Payload | null> }>();
const route = useRoute();
const root = ref<HTMLElement | null>(null);
const width = ref(Infinity);
const at = typeof route.query.at === "string" ? { at: route.query.at } : null;
const declaring = ref(at !== null);
const notes = ref<string[]>([]);
// The report that was on file when filing it again failed.
const before = ref<string | null>();
const behind = computed(() => before.value === props.modified);

useShellWidth(root, (found) => (width.value = found));

// Ends with the report filed again even when the person has left: the confirmation outlives this view.
async function declare(run: Run, body: Record<string, unknown>): Promise<Payload | null> {
  before.value = undefined;
  notes.value = [];
  const result = await confirmThen(run.replace("POST ", ""), body, { action: "Declare author", open: false });
  if (!result) return null;
  notes.value = wordsOf(result);
  const filed = await props.refile().catch(() => null);
  if (!filed) before.value = props.modified;
  declaring.value = false;
  await nextTick();
  if (document.activeElement === document.body) root.value?.querySelector<HTMLElement>("[data-declare-author]")?.focus();
  return result.payload;
}
</script>

<template>
  <div ref="root" class="flex w-full flex-col items-start gap-3">
    <div v-if="authors?.length" data-authors class="w-full overflow-x-auto rounded-md border">
      <table class="w-full [&_td]:py-2 [&_td]:align-top [&_th]:py-1.5" :class="width < ROOMY ? 'text-xs [&_td]:px-1 [&_th]:px-1' : '[&_td]:px-3 [&_th]:px-3'">
        <thead class="bg-muted border-b text-xs">
          <tr>
            <th scope="col" class="text-start">Author</th>
            <th v-for="[name, label] in COUNTS" :key="name" scope="col" class="text-end">{{ label }}</th>
            <th scope="col" class="text-end">Share</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="each in authors" :key="each.author" data-author class="border-b last:border-b-0">
            <th scope="row" class="min-w-16 text-start font-normal wrap-anywhere">
              {{ each.author }}
              <span v-if="each.note" class="text-muted-foreground block text-xs">{{ each.note }}</span>
            </th>
            <td v-for="[name] in COUNTS" :key="name" class="text-end tabular-nums">{{ each[name] }}</td>
            <td class="text-end whitespace-nowrap tabular-nums">{{ each.share }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>Text that changed with no record of who changed it counts as a person's. If an agent or someone else wrote it, say so here.</p>
    <Button data-declare-author size="sm" variant="outline" :aria-expanded="declaring" @click="declaring = !declaring">Declare author…</Button>
    <fieldset v-if="declaring" data-declare-form :disabled="waits" class="w-full rounded-md border p-3">
      <RunsView :runs="[DECLARE]" :fixed="{ draft }" :preset="{ author: 'agents', ...at }" title="Declare author" :file="declare" />
    </fieldset>
    <p v-for="note in notes" :key="note" data-declare-note>{{ note }}</p>
    <p v-if="behind" data-declare-behind role="alert" class="text-destructive">The author is declared, but this report was not filed again, so it is from before.</p>
  </div>
</template>
