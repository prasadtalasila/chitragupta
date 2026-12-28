<script setup lang="ts">
import type { HeadingMismatch } from "@/api/skeleton";
import { Button } from "@/components/ui/button";

// The same three choices on a Skeleton card and under the section in the Outline step, whichever file was changed.
// `waits`: why the two that write a file cannot now. `shut`: why the draft's text cannot be edited.
defineProps<{ mismatch: HeadingMismatch; size: "xs" | "sm"; waits?: string | null; shut?: string | null }>();
const emit = defineEmits<{ draft: []; outline: []; leave: [] }>();

// The words of `text` that `other` does not have in that place, from the first that differs to the last.
function parts(text: string, other: string): [string, string, string] {
  const [mine, theirs] = [text.split(" "), other.split(" ")];
  let first = 0;
  while (first < mine.length && mine[first] === theirs[first]) first++;
  let last = 0;
  while (last < mine.length - first && last < theirs.length - first && mine.at(-1 - last) === theirs.at(-1 - last)) last++;
  const end = mine.length - last;
  const spaced = (words: string[], before: boolean) => (words.length ? (before ? `${words.join(" ")} ` : ` ${words.join(" ")}`) : "");
  return [spaced(mine.slice(0, first), true), mine.slice(first, end).join(" "), spaced(mine.slice(end), false)];
}
</script>

<template>
  <div class="flex flex-col gap-1.5">
    <template v-if="mismatch.draft">
      <p v-for="[name, text, other] in [['Outline', mismatch.outline, mismatch.draft], ['Draft', mismatch.draft, mismatch.outline]] as const" :key="name" :data-heading-of="name">
        <span class="text-muted-foreground">{{ name }}: </span>{{ parts(text, other)[0] }}<strong class="font-semibold">{{ parts(text, other)[1] }}</strong>{{ parts(text, other)[2] }}
      </p>
    </template>
    <p v-else><span class="text-muted-foreground">Outline: </span>{{ mismatch.outline }}<br><span class="text-muted-foreground">No heading of the draft is like it.</span></p>
    <slot />
    <p v-if="waits || shut" data-heading-waits class="text-muted-foreground">{{ waits || shut }}</p>
    <div class="flex flex-wrap gap-1.5">
      <template v-if="mismatch.draft">
        <Button :size="size" data-use-drafts :disabled="Boolean(waits)" @click="emit('draft')">Use the draft's heading</Button>
        <Button :size="size" variant="outline" data-use-outlines :disabled="Boolean(waits || shut)" @click="emit('outline')">Use the outline's heading</Button>
      </template>
      <Button :size="size" variant="outline" data-leave-both @click="emit('leave')">Leave both</Button>
    </div>
  </div>
</template>
