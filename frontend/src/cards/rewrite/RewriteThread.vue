<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { REWRITE } from "./context";
import { type HeldThread, latestAt } from "./held";
import InSentence from "./InSentence.vue";
import ReplyPart from "./ReplyPart.vue";

const props = defineProps<{ thread: HeldThread }>();
const emit = defineEmits<{ stopped: [] }>();
const rewrite = inject(REWRITE)!;
const shown = computed(() => latestAt(props.thread));
// Only a reply tells the text round the words.
const kept = computed(() => props.thread.rounds.findLast((round) => round.reply)?.reply);
const last = computed(() => props.thread.rounds.length - 1);

function stop(): void {
  emit("stopped");
  void rewrite.stop();
}
</script>

<template>
  <div>
    <p class="text-muted-foreground font-medium">Now</p>
    <InSentence class="border-foreground/30" :lead="kept?.lead ?? ''" :words="thread.selected" :trail="kept?.trail ?? ''" />
  </div>
  <template v-for="(round, index) in thread.rounds" :key="index">
    <p data-asked class="bg-accent text-foreground ms-6 rounded px-2 py-1 wrap-anywhere">{{ index ? round.asked : thread.label }}</p>
    <ReplyPart v-if="round.reply && index === shown" :reply="round.reply" />
    <details v-else-if="round.reply" class="text-muted-foreground">
      <summary class="truncate">Earlier: {{ round.reply.words }}</summary>
      <p class="wrap-anywhere">{{ round.reply.words }}</p>
    </details>
    <p v-else-if="round.why" data-why class="wrap-anywhere">{{ round.why }}</p>
    <p v-else-if="thread.state === 'writing'" class="text-muted-foreground flex items-center gap-2">
      Working… <Button v-if="rewrite.running(thread)" size="xs" variant="outline" @click="stop">Stop</Button>
    </p>
    <p v-if="index === last && round.kept && round.kept[0] < round.kept[1] && thread.state !== 'writing'" data-kept class="text-muted-foreground">{{ round.kept[0] }} of {{ round.kept[1] }} kept papers were read</p>
  </template>
</template>
