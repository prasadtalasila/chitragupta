<script setup lang="ts">
import { computed, inject, nextTick, ref, useId } from "vue";

import FindSource from "@/cards/FindSource.vue";
import { MOVED } from "@/cards/follow";
import { Button } from "@/components/ui/button";

import { ENDED, REWRITE, type RewriteRow } from "./context";
import { latest, unsupported } from "./held";
import { MAX_INSTRUCTION } from "./limits";
import RewriteThread from "./RewriteThread.vue";

const props = defineProps<{ row: RewriteRow }>();
const rewrite = inject(REWRITE)!;
const root = ref<HTMLElement | null>(null);
const box = ref<HTMLInputElement | null>(null);

const thread = computed(() => props.row.thread);
const reply = computed(() => latest(thread.value));
const none = computed(() => unsupported(thread.value));
const first = computed(() => thread.value.rounds.length === 1 && thread.value.state === "writing");
const blocked = computed(() => rewrite.blocked(thread.value));
const why = useId();
const typed = computed({ get: () => rewrite.typed[thread.value.id] ?? "", set: (words: string) => (rewrite.typed[thread.value.id] = words) });

// A button that goes or is disabled would drop the focus.
async function toRow(): Promise<void> {
  const row = root.value!.closest("[data-rewrite-card]")!.querySelector<HTMLElement>("[data-row-toggle]")!;
  await nextTick();
  row.focus();
}

function accept(): void {
  rewrite.accept(thread.value);
  void toRow();
}

function again(): void {
  void rewrite.again(thread.value);
  void toRow();
}

function send(): void {
  void rewrite.send(thread.value);
  box.value!.focus();
}
</script>

<template>
  <div ref="root">
    <div v-if="row.accepted" data-accepted class="text-muted-foreground flex flex-col gap-1.5">
      <p>accepted, save to keep</p>
      <p>On Save: new words are credited to the agent, kept words keep their author, and revisions.md gets one line.</p>
    </div>
    <div v-else class="flex flex-col gap-2">
      <RewriteThread :thread="thread" @stopped="toRow" />
      <p v-if="thread.ended" data-ended>{{ ENDED }}</p>
      <p v-if="row.edited" class="text-muted-foreground">edited; goes at the next save if the sentence changed</p>
      <div class="flex flex-wrap items-center gap-1.5">
        <Button v-if="reply" size="xs" :disabled="row.edited || rewrite.writing(thread)" @click="accept">Accept</Button>
        <template v-if="none">
          <Button v-if="rewrite.canFind(thread)" size="xs" @click="rewrite.find(thread)">Find a source</Button>
          <span v-else data-too-long class="text-muted-foreground">This sentence is too long to search</span>
        </template>
        <Button v-if="!first && !thread.ended" size="xs" variant="outline" class="disabled:pointer-events-auto" :disabled="blocked !== null" :title="blocked ?? undefined" :aria-describedby="blocked === null ? undefined : why" @click="again">Again</Button>
        <Button size="xs" variant="outline" @click="rewrite.reject(thread)">{{ none || thread.ended ? "Close" : "Reject" }}</Button>
      </div>
      <FindSource v-if="none" :finder="rewrite.finder" :of="thread.id" />
      <form v-if="!first && !thread.ended" class="flex gap-1.5" @submit.prevent="send">
        <input ref="box" v-model="typed" data-refine :maxlength="MAX_INSTRUCTION" autocomplete="off" placeholder="Refine it: “again, and lead with…”" aria-label="Refine it" class="border-input bg-background min-w-0 flex-1 rounded-md border px-2 py-1">
        <Button type="submit" size="xs" variant="outline" class="disabled:pointer-events-auto" :disabled="blocked !== null || !typed.trim()" :title="blocked ?? undefined" :aria-describedby="blocked === null ? undefined : why">Send</Button>
      </form>
      <p v-if="!first && !thread.ended && blocked !== null" :id="why" class="text-muted-foreground text-xs">{{ blocked }}</p>
      <p v-if="rewrite.refused[thread.id] || rewrite.missed === row.id" role="alert" class="text-destructive">{{ rewrite.refused[thread.id] || MOVED }}</p>
    </div>
  </div>
</template>
