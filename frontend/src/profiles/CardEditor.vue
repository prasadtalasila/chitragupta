<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";

import { DELETE } from "@/api/profile";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import MovedChoice from "@/editor/MovedChoice.vue";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useProfileStore } from "@/stores/profile";

import { cardFile, reviseAsk } from "./ask";
import { fromMarkdown, toMarkdown } from "./cardText";
import CopyCard from "./CopyCard.vue";
import SectionsEdit from "./SectionsEdit.vue";
import type { OpenCard } from "./useCard";
import { cardPath, CARDS_PATH } from "./views";

const GONE = "The card's file was moved or deleted. Its text is kept here: save it as a new file, or leave it.";

const props = defineProps<{ card: OpenCard }>();
const store = useProfileStore();
const router = useRouter();
const fill = useFillPrompt();
const copying = ref(false);
const failed = ref<string | null>(null);
const row = computed(() => props.card.row!);
const own = computed(() => !row.value.sample);
// The page stays in Markdown while the text has problems, or may have: Sections could not show what they are about.
// What says so, by its id.
const blocked = computed(() => {
  if (props.card.mode === "sections") return undefined;
  return props.card.problems.length ? "card-problems-why" : props.card.unchecked === null ? undefined : "card-unchecked-why";
});
const uncheckedWhy = computed(() =>
  [`The text could not be checked${blocked.value ? ", so Sections stays closed" : ""}.`, props.card.unchecked, ...(own.value ? ["You can still save it."] : [])].join(" "),
);
const alert = computed(() => (props.card.gone ? GONE : props.card.problem || failed.value));
const state = computed(() => (props.card.dirty ? "Unsaved changes" : props.card.gone ? "Not on disk" : "Saved on disk"));
const shown = computed(() => toMarkdown(props.card.text));

async function remove(): Promise<void> {
  const { name } = row.value;
  failed.value = null;
  try {
    if ((await confirmThen(DELETE, { name }, { action: "Delete", open: false })) === null) return;
  } catch (error) {
    failed.value = writeProblem(error);
    return;
  }
  props.card.drop();
  void store.load();
  await router.push(CARDS_PATH);
}

function copied(name: string): void {
  void store.load();
  void router.push(cardPath(name));
}
</script>

<template>
  <div class="flex flex-col gap-3" data-card-editor>
    <div class="flex flex-wrap items-center gap-2">
      <template v-if="own">
        <Button size="sm" data-card-save :disabled="card.busy" @click="card.save()">Save</Button>
        <UnavailableButton v-if="card.dirty || card.gone" why="Save first: the agent reads the saved file" data-card-revise>Ask agent to revise…</UnavailableButton>
        <Button v-else size="sm" variant="outline" data-card-revise @click="fill(reviseAsk(row.name), 'Request added to the prompt')">Ask agent to revise…</Button>
        <Button size="sm" variant="outline" data-card-delete @click="remove">Delete…</Button>
      </template>
      <Button v-else size="sm" @click="copying = true">Copy to edit</Button>
      <div role="group" aria-label="View" class="ms-auto flex shrink-0">
        <ToggleButton class="rounded-e-none focus-visible:z-10 aria-disabled:opacity-50" data-card-mode="sections" :pressed="card.mode === 'sections'" :aria-disabled="blocked ? true : undefined" :aria-describedby="blocked" @click="blocked || card.show('sections')">Sections</ToggleButton>
        <ToggleButton class="rounded-s-none focus-visible:z-10" data-card-mode="markdown" :pressed="card.mode === 'markdown'" @click="card.show('markdown')">Markdown</ToggleButton>
      </div>
    </div>
    <p class="text-muted-foreground text-xs">
      <template v-if="own"><span data-card-state>{{ state }}</span> · <span class="break-all">{{ cardFile(row.name) }}</span></template>
      <template v-else>A sample, which is never changed. Copy it to make one of your own.</template>
    </p>
    <p v-if="alert" role="alert" class="text-destructive">{{ alert }}</p>
    <div v-if="card.gone" class="flex flex-wrap items-center gap-2">
      <Button size="sm" variant="outline" data-card-again :disabled="card.busy" @click="card.save(null)">Save it as a new file</Button>
    </div>
    <MovedChoice v-if="card.theirs" :mine="card.text" :theirs="card.theirs.text" @discard="card.discard()" @keep="card.save(card.theirs.expect)" />
    <div v-if="card.problems.length" role="status" data-card-problems class="flex flex-col gap-1 rounded-md border border-amber-500 p-3">
      <p id="card-problems-why" class="font-semibold">{{ blocked ? "Mend these to save the card or to open Sections." : "Mend these to save the card." }}</p>
      <ul class="flex list-disc flex-col gap-0.5 ps-5">
        <li v-for="(found, index) in card.problems" :key="index">Line {{ found.line }}: {{ found.text }}</li>
      </ul>
    </div>
    <p v-if="card.unchecked" role="status" data-card-unchecked class="text-muted-foreground flex flex-wrap items-center gap-2">
      <span id="card-unchecked-why">{{ uncheckedWhy }}</span>
      <Button size="sm" variant="outline" @click="card.recheck()">Check again</Button>
    </p>
    <SectionsEdit v-if="card.mode === 'sections'" :text="card.text" :readonly="!own" @change="card.write" />
    <textarea
      v-else
      data-card-markdown
      aria-label="The card as Markdown"
      spellcheck="false"
      rows="28"
      :value="shown"
      :readonly="!own"
      class="border-input bg-background read-only:bg-muted w-full resize-y rounded-md border p-3 font-mono text-xs leading-relaxed"
      @input="card.write(fromMarkdown(card.text, ($event.target as HTMLTextAreaElement).value))"
    />
    <CopyCard v-if="!own" v-model:open="copying" :name="row.name" :title="row.title" @copied="copied" />
  </div>
</template>
