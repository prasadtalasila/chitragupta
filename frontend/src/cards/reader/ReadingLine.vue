<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";

import type { ReadingEvent } from "@/api/generated/webapp/agent-event";
import { Button } from "@/components/ui/button";
import { clockOf } from "@/lib/day";
import { useAgentStore } from "@/stores/agent";
import { useProfileStore } from "@/stores/profile";
import { useHold } from "@/workspace/hold";

import { onlyReading } from "./ask";

// The readings of a draft while they run, and once how each ended.
const props = defineProps<{ draft: string }>();
const [agent, profile] = [useAgentStore(), useProfileStore()];
const { held } = useHold(() => props.draft);
// Once the card has its title, or a reader would hear the line twice.
const named = computed(() => profile.cards !== null || profile.problem !== null);
// One under way shows only while the page hears from the agent.
const heard = computed(() => agent.view === "conversation" || agent.view === "empty");
const mine = computed(() => Object.values(agent.readings).filter((one) => one.draft === props.draft && (heard.value || one.says !== null)));
const readings = computed(() => (named.value ? mine.value : []));
// The one whose Cancel would stop more than itself, until the person has answered.
const asked = ref<string | null>(null);
const root = ref<HTMLElement | null>(null);

watch(() => mine.value.length > 0 && !named.value, (now) => now && void profile.load(), { immediate: true });

const EDITS = " You can keep editing. If you change a sentence before it is done, a finding about it will not show.";

function says({ card, started, state, says: over }: ReadingEvent): string {
  const reader = profile.labelOf(card);
  if (over !== null) return `Reading as ${reader}: ${over}`;
  if (state === "saving") return `Saving the findings of the reading as ${reader}.`;
  if (state === "stopping") return `Stopping the reading as ${reader}…`;
  return `Reading as ${reader}, started ${clockOf(started)}.${held.value ? "" : EDITS}`;
}

const sent = computed(() => agent.items.findLast((item) => item.kind === "prompt")?.text ?? "");
const alone = (one: ReadingEvent) => Object.values(agent.readings).filter(({ says: over }) => over === null).length === 1 && onlyReading(sent.value, one);
const asks = (one: ReadingEvent) => asked.value === one.id && one.state === "reading";

// The button pressed goes or changes, and the keyboard goes on from the one in its place.
async function focus(id: string): Promise<void> {
  await nextTick();
  root.value!.querySelector<HTMLElement>(`[data-reading="${id}"] button`)?.focus();
}

function press(one: ReadingEvent): void {
  if (one.says !== null) return void delete agent.readings[one.id];
  if (one.state !== "reading") return;
  if (alone(one)) return void agent.cancelReading(one.id);
  asked.value = one.id;
  void focus(one.id);
}

function answer(one: ReadingEvent, stop: boolean): void {
  asked.value = null;
  if (stop) void agent.cancelReading(one.id);
  void focus(one.id);
}
</script>

<template>
  <!-- Always in the page, so that a screen reader hears each change of it, and only what changed. -->
  <div ref="root" role="status" aria-atomic="false" data-readings :class="readings.length ? 'flex shrink-0 flex-col gap-1' : 'sr-only'">
    <div v-for="one in readings" :key="one.id" :data-reading="one.id" :data-state="one.state" class="bg-accent flex flex-wrap items-center gap-2 rounded-md px-3 py-1 text-sm">
      <span class="min-w-48 flex-1 wrap-anywhere">{{ says(one) }}</span>
      <template v-if="asks(one)">
        <span data-reading-more class="font-medium">Your request asks for more than this reading. Cancelling stops all of it.</span>
        <Button size="sm" variant="outline" @click="answer(one, true)">Stop the whole request</Button>
        <Button size="sm" variant="outline" @click="answer(one, false)">Keep it running</Button>
      </template>
      <Button v-else size="sm" variant="outline" data-reading-press class="aria-disabled:opacity-50" :aria-disabled="(one.says === null && one.state !== 'reading') || undefined" @click="press(one)">{{ one.says === null ? "Cancel" : "Close" }}</Button>
    </div>
  </div>
</template>
