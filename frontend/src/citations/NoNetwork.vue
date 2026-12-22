<script setup lang="ts">
import { computed } from "vue";

import type { CitationsAbsent } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import { useCitationsStore } from "@/stores/citations";

const props = defineProps<{ payload: CitationsAbsent }>();
const citations = useCitationsStore();
const heading = computed(() => props.payload.message.split("\n")[0]);

// The core's message as blocks: its paragraphs, re-flowed, and the command on a line of its own.
const blocks = computed(() => {
  const { message, build } = props.payload;
  return message
    .split("\n")
    .slice(1)
    .join("\n")
    .split("\n\n")
    .flatMap((block) => {
      const lines = block.split("\n").map((line) => line.trim());
      const text = lines.filter((line) => line !== build).join(" ");
      return lines.includes(build) ? [{ text, command: false }, { text: build, command: true }] : [{ text, command: false }];
    });
});
</script>

<template>
  <section aria-labelledby="no-network" class="flex max-w-xl flex-col items-start gap-3">
    <h3 id="no-network" class="font-semibold">{{ heading }}</h3>
    <template v-for="(block, index) in blocks" :key="index">
      <pre v-if="block.command" class="bg-muted w-full rounded-md p-3 font-mono whitespace-pre-wrap">{{ block.text }}</pre>
      <p v-else :class="blocks[index - 1]?.command ? 'text-muted-foreground text-xs' : ''">
        <template v-for="(part, at) in block.text.split(payload.path)" :key="at"><code v-if="at" class="font-mono">{{ payload.path }}</code>{{ part }}</template>
      </p>
    </template>
    <Button variant="outline" size="sm" @click="citations.checkAgain()">Check again</Button>
  </section>
</template>
