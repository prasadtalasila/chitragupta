<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from "vue";

import type { AgendaEntry, AgendaItemEntry } from "@/api/generated/draft/dossier/status";
import { writeProblem } from "@/api/problems";
import { acceptSources, unacceptSources } from "@/api/sources";
import ActionButton from "@/actions/ActionButton.vue";
import { action } from "@/actions/actions";
import { confirmThen } from "@/authored/confirm";
import { IN_ANOTHER_SENSE } from "@/cards/reader/labels";
import { Button } from "@/components/ui/button";
import { useConsoleStore } from "@/stores/console";
import { useProfileStore } from "@/stores/profile";

import { useReaderAgenda } from "./useReaderAgenda";

const props = defineProps<{ agenda: AgendaEntry | null; draft: string }>();
const emit = defineEmits<{ accepted: [] }>();
const profile = useProfileStore();
const log = useConsoleStore();
// What each finding's last answer said, by its id.
const said = reactive<Record<string, string>>({});
const busy = ref(false);
// The last finding answered, which its Undo brings back. Its line stands where its row was; `left`: the row has gone.
const answered = ref<{ id: string; at: number; left: boolean; words: string; problem: string } | null>(null);
// The finding an Undo is bringing back, whose row takes the focus.
const back = ref<string | null>(null);
const root = ref<HTMLElement | null>(null);
useReaderAgenda(() => props.draft, () => props.agenda, busy, () => emit("accepted"));

const items = computed(() => props.agenda?.items ?? []);
const rows = computed(() => {
  const found: (AgendaItemEntry | null)[] = items.value.filter((item) => item.id !== answered.value?.id);
  if (answered.value) found.splice(answered.value.at, 0, null);
  return found;
});
const has = (id: string) => items.value.some((item) => item.id === id);
const placeOf = (id: string) => items.value.findIndex((item) => item.id === id);
const titleOf = ({ summary, reading }: AgendaItemEntry) => reading?.term ?? reading?.quote ?? summary;
const byReader = ({ class: kind }: AgendaItemEntry) => kind === "reader-correction" || kind === "reader-wording";
const about = (item: AgendaItemEntry) => [item.class, item.section, item.citekey, item.reading ? `found by ${item.reading.cards.map((card) => profile.readerOf(card)).join(", ")}` : null].filter(Boolean).join(" · ");

watch(
  () => items.value.some((item) => item.reading),
  (some) => some && !profile.cards && void profile.load(),
  { immediate: true },
);

// Back on the list by another route: there is nothing left to undo.
watch(items, () => {
  if (answered.value) {
    if (answered.value.left && has(answered.value.id)) answered.value = null;
    else answered.value.left = !has(answered.value.id);
  }
  if (back.value === null || !has(back.value)) return;
  void focusOn(`[data-agenda-item="${back.value}"]`, true);
  back.value = null;
});

// The button pressed has gone with its row, or with its line.
// `lost`: only if the person has not gone elsewhere since.
async function focusOn(selector: string, lost = false): Promise<void> {
  await nextTick();
  if (lost && document.activeElement !== document.body) return;
  const row = root.value?.querySelector<HTMLElement>(selector);
  row?.querySelector<HTMLElement>("button")?.focus();
  // The whole of it: the focus alone brings only the button in sight.
  row?.scrollIntoView?.({ block: "nearest" });
}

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

// `at`: its place when it was pressed, since a refresh may have taken it off the list by now.
function settled(item: AgendaItemEntry, at: number, word: string): void {
  delete said[item.id];
  answered.value = { id: item.id, at, left: !has(item.id), words: `${word}: ${titleOf(item)}`, problem: "" };
  void focusOn("[data-agenda-answered]");
  emit("accepted");
}

// One finding per click, through its confirmation: the person accepts it, never the page.
async function accept(item: AgendaItemEntry): Promise<void> {
  const at = placeOf(item.id);
  try {
    const result = await confirmThen("/api/review/agenda/accept", { draft: props.draft, accept: [item.id] }, { action: "Accept finding" });
    if (result !== null) settled(item, at, "Accepted");
  } catch (error) {
    said[item.id] = writeProblem(error);
  }
}

// A reader's finding is a model's judgement: one click dismisses it, as on its card beside the draft.
async function dismiss(item: AgendaItemEntry): Promise<void> {
  if (busy.value) return;
  const at = placeOf(item.id);
  const problem = await send(() => acceptSources(props.draft, [item.id]));
  if (problem === null) settled(item, at, "Dismissed");
  else said[item.id] = problem;
}

async function undo(): Promise<void> {
  if (busy.value) return;
  const last = answered.value!;
  const problem = await send(() => unacceptSources(props.draft, [last.id]));
  if (problem !== null) return void (last.problem = problem);
  answered.value = null;
  back.value = last.id;
  emit("accepted");
}
</script>

<template>
  <p v-if="!agenda">No agenda filed for this draft.</p>
  <ul v-else ref="root" class="flex flex-col gap-3 text-sm">
    <template v-for="item in rows" :key="item?.id ?? 'answered'">
      <li v-if="item" :data-agenda-item="item.id" class="flex flex-col items-start gap-1 border-b pb-2 wrap-anywhere">
        <template v-if="item.reading">
          <p v-if="item.reading.term" data-agenda-term class="font-semibold">{{ item.reading.term }}</p>
          <blockquote class="border-s-2 ps-2 whitespace-pre-line">{{ item.reading.quote }}</blockquote>
          <p v-if="item.reading.sense" data-agenda-sense class="text-muted-foreground">{{ IN_ANOTHER_SENSE }}</p>
          <p data-agenda-why class="whitespace-pre-line">{{ item.reading.why }}</p>
          <p data-agenda-fix class="whitespace-pre-line"><strong>Suggested:</strong> {{ item.reading.fix }}</p>
        </template>
        <p v-else>{{ item.summary }}</p>
        <p data-agenda-about class="text-muted-foreground text-xs">{{ about(item) }}</p>
        <Button v-if="byReader(item)" size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-label="`Dismiss finding: ${titleOf(item)}`" :aria-disabled="busy || undefined" @click="dismiss(item)">Dismiss</Button>
        <ActionButton v-else :action="action('accept-finding')" :label="`Accept finding: ${item.summary}`" @run="accept(item)" />
        <p v-if="said[item.id]" role="status" class="text-xs">{{ said[item.id] }}</p>
      </li>
      <li v-else class="border-b pb-2">
        <p data-agenda-answered role="status" class="bg-accent flex flex-wrap items-center gap-2 rounded px-2 py-1 wrap-anywhere">
          <span class="line-clamp-3 min-w-0">{{ answered!.words }}</span>{{ " " }}
          <Button size="sm" variant="outline" :aria-disabled="busy || undefined" @click="undo">Undo</Button>{{ " " }}
          <span v-if="answered!.problem" class="text-destructive">{{ answered!.problem }}</span>
        </p>
      </li>
    </template>
  </ul>
</template>
