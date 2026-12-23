<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { api } from "./bus"; import Actions from "./Actions.vue";
defineProps<{ row: any }>();
</script>
<template>
  <Actions v-if="!row.t" />
  <div v-else-if="row.t.state === 'accepted'" class="flex flex-col gap-1.5">
    <p class="text-muted-foreground">accepted, save to keep</p>
    <p class="text-muted-foreground">On Save: new words are credited to the agent, kept words keep their author, and revisions.md gets one line.</p>
  </div>
  <div v-else class="flex flex-col gap-2">
    <div><p class="text-muted-foreground font-medium">Now</p><blockquote class="border-foreground/30 border-s-2 ps-2">{{ row.t.quote }}</blockquote></div>
    <template v-for="(turn, i) in row.t.turns" :key="i">
      <p class="bg-accent ms-6 rounded px-2 py-1">{{ turn.ask }}</p>
      <p v-if="!turn.text && !turn.why" class="text-muted-foreground flex items-center gap-2">Working… <Button size="xs" variant="outline">Stop</Button></p>
      <details v-else-if="i < row.t.turns.length - 1" class="text-muted-foreground"><summary class="truncate">Earlier: {{ turn.text }}</summary></details>
      <template v-else>
        <div v-if="turn.text"><p class="text-muted-foreground font-medium">Suggested<span v-if="turn.meta" class="font-normal"> · {{ turn.meta }}</span></p><blockquote class="border-primary border-s-2 ps-2">{{ turn.text }}</blockquote></div>
        <p v-if="turn.why">{{ turn.why }}</p>
        <div v-if="turn.evidence" class="rounded border px-2 py-1"><p class="font-medium">Kept evidence · {{ turn.evidence.key }}</p><p class="italic">“{{ turn.evidence.quote }}”</p></div>
        <p v-for="one in turn.warnings" :key="one" class="bg-accent rounded px-1.5 py-1">⚠ {{ one }}</p>
      </template>
    </template>
    <template v-if="row.t.state === 'ready'">
      <div class="flex flex-wrap gap-1.5">
        <Button v-if="row.t.turns.at(-1).text" size="xs" data-accept @click="api.accept(row.t)">Accept</Button>
        <Button v-if="row.t.turns.at(-1).none" size="xs">Mark as uncited</Button>
        <Button v-if="row.t.turns.at(-1).none" size="xs" variant="outline">Find a source</Button>
        <Button size="xs" variant="outline">Again</Button><Button size="xs" variant="outline">{{ row.t.turns.at(-1).none ? "Close" : "Reject" }}</Button>
      </div>
      <div class="flex gap-1.5"><input placeholder="Refine it: “again, and lead with…”" aria-label="Refine it" class="border-input bg-background min-w-0 flex-1 rounded-md border px-2 py-1" /><Button size="xs" variant="outline">Send</Button></div>
    </template>
  </div>
</template>
