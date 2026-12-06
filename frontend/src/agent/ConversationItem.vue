<script setup lang="ts">
import DraftName from "@/drafts/DraftName.vue";
import MarkedText from "@/search/MarkedText.vue";
import { useSearchStore } from "@/stores/search";

import GateItem from "./GateItem.vue";
import type { Item } from "./reduce";
import RollbackItem from "./RollbackItem.vue";

const props = defineProps<{ item: Item }>();
const search = useSearchStore();

const ENDS = { interrupted: "Stopped", error: "The turn ended with an error" } as const;

// A field's marks, in the order search/matches.ts's itemTexts names the item's words.
function marks(field: number) {
  return search.marksAt("agent", `${props.item.key}:${field}`);
}
</script>

<template>
  <li v-if="item.kind !== 'end' || item.stop !== 'done'" class="flex flex-col gap-1" :data-item="item.kind">
    <span v-if="item.agent" class="text-muted-foreground text-xs">subagent</span>
    <p v-if="item.kind === 'prompt'" class="bg-muted ms-6 rounded-md p-2 whitespace-pre-wrap">
      <span class="sr-only">You: </span><MarkedText :text="item.text" v-bind="marks(0)" />
    </p>
    <p v-else-if="item.kind === 'text'" class="whitespace-pre-wrap"><MarkedText :text="item.text" v-bind="marks(0)" /></p>
    <details v-else-if="item.kind === 'command'" class="rounded-md border p-2">
      <summary class="cursor-pointer font-mono text-xs break-all"><MarkedText :text="item.subject" v-bind="marks(0)" /></summary>
      <p v-if="item.result === null" class="text-muted-foreground mt-2 text-xs">Running…</p>
      <template v-else>
        <p v-if="!item.result.ok" class="mt-2 text-xs font-semibold">It failed.</p>
        <pre class="mt-2 overflow-x-auto text-xs whitespace-pre-wrap"><MarkedText :text="item.result.output" v-bind="marks(1)" /></pre>
        <p v-if="item.result.truncated" class="text-muted-foreground text-xs">(output truncated)</p>
      </template>
    </details>
    <div v-else-if="item.kind === 'refusal'" class="rounded-md border border-dashed p-2">
      <p class="font-mono text-xs break-all"><MarkedText :text="item.subject" v-bind="marks(0)" /></p>
      <p class="whitespace-pre-wrap"><MarkedText :text="item.message" v-bind="marks(1)" /></p>
    </div>
    <p v-else-if="item.kind === 'error'" class="whitespace-pre-wrap"><MarkedText :text="item.message" v-bind="marks(0)" /></p>
    <p v-else-if="item.kind === 'answered'" class="text-muted-foreground text-xs">{{ item.text }}</p>
    <p v-else-if="item.kind === 'scope'" class="text-muted-foreground text-xs">
      <template v-if="item.draft">You let the agent write <DraftName :draft="item.draft" />.</template>
      <template v-else>No draft: the agent reads only.</template>
    </p>
    <GateItem v-else-if="item.kind === 'gate'" :gate="item.gate" />
    <RollbackItem v-else-if="item.kind === 'rollback'" :rollback="item.rollback" />
    <p v-else class="text-muted-foreground text-xs">{{ ENDS[item.stop as keyof typeof ENDS] }}</p>
  </li>
</template>
