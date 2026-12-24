<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";
import HeadingChoice from "@/skeleton/HeadingChoice.vue";
import type { SkeletonItem } from "@/skeleton/rows";

import { SKELETON, type SkeletonRow } from "./context";

const props = defineProps<{ row: SkeletonRow }>();
const skeleton = inject(SKELETON)!;
const item = computed(() => props.row.item);

const WHY = {
  no_source: "It cites no source.",
  uncited_in_survey: "It is marked uncited, and every point of a survey needs a source.",
} as const;

function why(found: Extract<SkeletonItem, { kind: "support" }>): string {
  return found.fault === "no_evidence" ? `evidence.md has no block for ${found.missing.join(", ")}.` : WHY[found.fault];
}
</script>

<template>
  <div class="flex flex-col gap-1.5">
    <blockquote v-if="item.kind === 'claim' || item.kind === 'support'" data-words>“{{ item.entry.text }}”</blockquote>
    <blockquote v-else-if="item.kind === 'pick'" data-words>“{{ item.pick.words || item.entry.text }}”</blockquote>
    <blockquote v-else-if="item.kind === 'objective' || item.kind === 'unread'" data-words>“{{ item.text }}”</blockquote>
    <p v-if="row.edited" data-edited class="text-muted-foreground">changed in the open text · looked at again after you save</p>
    <template v-else-if="item.kind === 'claim'">
      <div class="flex flex-wrap gap-1.5">
        <Button size="xs" data-find @click="skeleton.find(item.entry.text)">Find a source</Button>
        <Button v-if="skeleton.textbook()" size="xs" variant="outline" data-uncited @click="skeleton.keep(item)">Keep as uncited</Button>
        <Button size="xs" variant="outline" data-drop @click="skeleton.drop(item)">Drop</Button>
      </div>
    </template>
    <template v-else-if="item.kind === 'pick'">
      <p v-if="!item.pick.digest" class="text-muted-foreground">No one pick of outline.md matches this line, so only the line can go.</p>
      <div class="flex flex-wrap gap-1.5">
        <Button v-if="item.pick.citekey" size="xs" data-add-point @click="skeleton.add(item)">Add as a point</Button>
        <Button v-if="item.pick.digest" size="xs" variant="outline" data-drop-both @click="skeleton.askDrop(item)">Drop here and in outline…</Button>
        <Button v-else size="xs" variant="outline" data-drop @click="skeleton.drop(item)">Drop here</Button>
      </div>
    </template>
    <template v-else-if="item.kind === 'reworded'">
      <p data-was><span class="text-muted-foreground">Was: </span>{{ item.was.text }}</p>
      <p data-now><span class="text-muted-foreground">Now: </span>{{ item.now.text }}</p>
      <div class="flex flex-wrap gap-1.5">
        <Button size="xs" data-same :disabled="skeleton.own.busy" @click="skeleton.settle(item.id, 'same')">Same point</Button>
        <Button size="xs" variant="outline" data-cut :disabled="skeleton.own.busy" @click="skeleton.settle(item.id, 'cut')">I cut the old one</Button>
      </div>
    </template>
    <HeadingChoice
      v-else-if="item.kind === 'heading'"
      :mismatch="item.mismatch"
      size="xs"
      @draft="skeleton.useDrafts(item)"
      @outline="skeleton.useOutlines(item)"
      @leave="skeleton.leave(item)"
    />
    <div v-else-if="item.kind === 'objective'">
      <Button size="xs" data-go-objectives @click="skeleton.editHere(item)">Go to objectives</Button>
    </div>
    <template v-else-if="item.kind === 'support'">
      <p class="text-muted-foreground">{{ why(item) }}</p>
      <div class="flex flex-wrap gap-1.5">
        <Button size="xs" data-find @click="skeleton.find(item.entry.text)">Find a source</Button>
        <Button v-if="skeleton.textbook() && item.fault === 'no_source'" size="xs" variant="outline" data-uncited @click="skeleton.keep(item)">Keep as uncited</Button>
        <Button size="xs" variant="outline" data-drop @click="skeleton.drop(item)">Drop</Button>
      </div>
    </template>
    <template v-else>
      <p class="text-muted-foreground">Open it with a marker, such as Point:, or delete it: the expansion waits for it.</p>
      <div><Button size="xs" data-edit-here @click="skeleton.editHere(item)">Edit here</Button></div>
    </template>
  </div>
</template>
