<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";

import type { AgendaEntry, AgendaItemEntry } from "@/api/generated/draft/dossier/status";
import { writeProblem } from "@/api/problems";
import { acceptSources, unacceptSources } from "@/api/sources";
import ActionButton from "@/actions/ActionButton.vue";
import { action } from "@/actions/actions";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { useConsoleStore } from "@/stores/console";
import { useProfileStore } from "@/stores/profile";

const props = defineProps<{ agenda: AgendaEntry | null; draft: string }>();
const emit = defineEmits<{ accepted: [] }>();
const profile = useProfileStore();
const log = useConsoleStore();
// What each finding's last answer said, by its id.
const said = reactive<Record<string, string>>({});
const busy = ref(false);
// The last finding answered, which its Undo brings back.
const answered = ref<{ id: string; words: string; problem: string } | null>(null);

const items = computed(() => props.agenda?.items ?? []);
const reading = ({ class: kind }: AgendaItemEntry) => kind === "reader-correction" || kind === "reader-wording";
const about = (item: AgendaItemEntry) => [item.class, item.section, item.citekey, item.cards.length ? `found by ${item.cards.map((card) => profile.labelOf(card)).join(", ")}` : null].filter(Boolean).join(" · ");

watch(
  () => items.value.some((item) => item.cards.length),
  (some) => some && !profile.cards && void profile.load(),
  { immediate: true },
);

async function send(work: () => Promise<object>): Promise<string | null> {
  busy.value = true;
  try {
    log.payload(await work(), false);
    return null;
  } catch (error) {
    log.refused("review agenda", error, false);
    return writeProblem(error);
  } finally {
    busy.value = false;
  }
}

function settled(item: AgendaItemEntry, word: string): void {
  delete said[item.id];
  answered.value = { id: item.id, words: `${word}: ${item.summary}`, problem: "" };
  emit("accepted");
}

// One finding per click, through its confirmation: the person accepts it, never the page.
async function accept(item: AgendaItemEntry): Promise<void> {
  try {
    const result = await confirmThen("/api/review/agenda/accept", { draft: props.draft, accept: [item.id] }, { action: "Accept finding" });
    if (result !== null) settled(item, "Accepted");
  } catch (error) {
    said[item.id] = writeProblem(error);
  }
}

// A reader's finding is a model's judgement: one click dismisses it, as on its card beside the draft.
async function dismiss(item: AgendaItemEntry): Promise<void> {
  if (busy.value) return;
  const problem = await send(() => acceptSources(props.draft, [item.id]));
  if (problem === null) settled(item, "Dismissed");
  else said[item.id] = problem;
}

async function undo(): Promise<void> {
  if (busy.value) return;
  const last = answered.value!;
  const problem = await send(() => unacceptSources(props.draft, [last.id]));
  if (problem !== null) return void (last.problem = problem);
  answered.value = null;
  emit("accepted");
}
</script>

<template>
  <p v-if="answered" data-agenda-answered role="status" class="bg-accent flex flex-wrap items-center gap-2 rounded px-2 py-1 text-sm wrap-anywhere">
    <span class="min-w-0">{{ answered.words }}</span>{{ " " }}
    <Button size="sm" variant="outline" :aria-disabled="busy || undefined" @click="undo">Undo</Button>{{ " " }}
    <span v-if="answered.problem" class="text-destructive">{{ answered.problem }}</span>
  </p>
  <p v-if="!agenda">No agenda filed for this draft.</p>
  <ul v-else class="flex flex-col gap-3 text-sm">
    <li v-for="item in items" :key="item.id" :data-agenda-item="item.id" class="flex flex-col items-start gap-1 border-b pb-2 wrap-anywhere">
      <p>{{ item.summary }}</p>
      <p data-agenda-about class="text-muted-foreground text-xs">{{ about(item) }}</p>
      <Button v-if="reading(item)" size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-label="`Dismiss finding: ${item.summary}`" :aria-disabled="busy || undefined" @click="dismiss(item)">Dismiss</Button>
      <ActionButton v-else :action="action('accept-finding')" :label="`Accept finding: ${item.summary}`" @run="accept(item)" />
      <p v-if="said[item.id]" role="status" class="text-xs">{{ said[item.id] }}</p>
    </li>
  </ul>
</template>
