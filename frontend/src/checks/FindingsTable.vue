<script setup lang="ts">
import { computed, ref } from "vue";

import type { CheckFinding } from "@/api/generated/review/results";
import { Button } from "@/components/ui/button";
import { useShellWidth } from "@/composables/useShellWidth";

import ShowInDraft from "./ShowInDraft.vue";

const PART = 20;
// The width from which the section and the button have columns of their own.
const COLUMNS = 440;

const props = defineProps<{ findings: readonly CheckFinding[]; finds: string }>();
const root = ref<HTMLElement | null>(null);
const width = ref(Infinity);
const count = ref(PART);
const drawn = computed(() => props.findings.slice(0, count.value));
const columns = computed(() => width.value >= COLUMNS);
const sectioned = computed(() => columns.value && props.findings.some((each) => each.section !== null));
const placed = computed(() => columns.value && props.findings.some((each) => each.line !== null));

useShellWidth(root, (found) => (width.value = found));
</script>

<template>
  <div ref="root" data-findings class="flex flex-col items-start gap-2">
    <div class="w-full overflow-x-auto rounded-md border">
      <table class="w-full [&_td]:px-3 [&_td]:py-2 [&_td]:align-top [&_th]:px-3 [&_th]:py-1.5 [&_th]:text-start">
        <thead class="bg-muted border-b text-xs">
          <tr>
            <th v-if="sectioned" scope="col">Section</th>
            <th scope="col">{{ finds }}</th>
            <th v-if="placed" scope="col"><span class="sr-only">Show</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="each in drawn" :key="each.id" data-finding class="border-b last:border-b-0">
            <td v-if="sectioned" class="max-w-40 min-w-24">{{ each.section }}</td>
            <td class="min-w-40 break-words">
              <p v-if="!columns && each.section" class="text-muted-foreground text-xs">{{ each.section }}</p>
              <p v-if="each.text" :class="each.line !== null && 'line-clamp-3'">{{ each.text }}</p>
              <p v-if="each.note" :class="each.text && 'text-muted-foreground text-xs'">{{ each.note }}</p>
              <p v-if="each.citekey" class="text-muted-foreground font-mono text-xs break-all">{{ each.citekey }}</p>
              <ShowInDraft v-if="!columns && each.line !== null" :line="each.line" class="mt-1" />
            </td>
            <td v-if="placed" class="w-px whitespace-nowrap"><ShowInDraft v-if="each.line !== null" :line="each.line" /></td>
          </tr>
        </tbody>
      </table>
    </div>
    <Button v-if="count < findings.length" data-findings-more size="sm" variant="ghost" @click="count += PART">Show more</Button>
  </div>
</template>
