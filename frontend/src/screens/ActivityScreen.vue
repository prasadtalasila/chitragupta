<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import ActivityFilters from "@/activity/ActivityFilters.vue";
import ActivityRows from "@/activity/ActivityRows.vue";
import { askOf, queryOf, type ActivityAsk } from "@/activity/ask";
import { getActivity } from "@/api/activity";
import type { ReviewActivityPayload } from "@/api/generated/review/activity";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";

type Chip = { name: "since" | "draft" | "stale"; label: string };

const route = useRoute();
const router = useRouter();
const layout = useLayoutStore();
const landing = useLandingStore();
const ask = computed(() => askOf(route.query));
const answer = ref<ReviewActivityPayload | null>(null);
const problem = ref<string | null>(null);
const filtersOpen = ref(false);
const narrow = computed(() => layout.tier === "narrow");
let asked = 0;

const chips = computed<Chip[]>(() => [
  ...(ask.value.since ? [{ name: "since", label: `since ${ask.value.since}` } as Chip] : []),
  ...(ask.value.draft ? [{ name: "draft", label: `draft ${ask.value.draft}` } as Chip] : []),
  ...(ask.value.stale ? [{ name: "stale", label: "stale only" } as Chip] : []),
]);

const summary = computed(() => {
  const found = answer.value!;
  const shown = `${found.summary.shown} of ${found.total} drafts`;
  return `${shown} · ${found.summary.with_stale} with stale reviews · ${found.summary.gate_failing} failing the gate`;
});

function go(next: ActivityAsk): void {
  filtersOpen.value = false;
  const query = queryOf(next);
  // The same filters again: the route does not move, so ask again here.
  if (JSON.stringify(query) === JSON.stringify(queryOf(ask.value))) void load(ask.value);
  else void router.push({ path: route.path, query });
}

function drop(name: Chip["name"]): void {
  go({ ...ask.value, [name]: name === "stale" ? false : undefined });
}

async function load(next: ActivityAsk): Promise<void> {
  const mine = ++asked;
  answer.value = null;
  problem.value = null;
  try {
    const found = await getActivity(next);
    if (mine === asked) answer.value = found;
    void landing.loadReviews();
  } catch (error) {
    if (mine === asked) problem.value = writeProblem(error);
  }
}

watch(ask, (next) => void load(next), { immediate: true });
</script>

<template>
  <ScreenLayout screen="activity">
    <template #flex>
      <PaneSection pane="main" title="Activity" lead>
        <section data-activity class="flex min-w-0 flex-col gap-4" :aria-busy="(answer === null && problem === null) || undefined">
          <template v-if="narrow">
            <Button variant="outline" size="sm" class="self-start" data-filters-button @click="filtersOpen = true">Filters ({{ chips.length }})</Button>
            <Sheet v-model:open="filtersOpen">
              <SheetContent side="bottom" class="p-4">
                <SheetTitle>Filters</SheetTitle>
                <SheetDescription>Which drafts the activity list shows.</SheetDescription>
                <ActivityFilters :key="route.fullPath" :ask="ask" @ask="go" />
              </SheetContent>
            </Sheet>
          </template>
          <ActivityFilters v-else :key="route.fullPath" :ask="ask" @ask="go" />
          <div class="flex flex-wrap items-center gap-2">
            <ul v-if="chips.length" class="flex flex-wrap items-center gap-1.5" aria-label="Filters">
              <li v-for="chip in chips" :key="chip.name" data-chip class="bg-muted/50 inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs">
                {{ chip.label }}
                <button type="button" class="hover:text-foreground text-muted-foreground rounded-full px-0.5" :aria-label="`Remove the ${chip.name} filter`" @click="drop(chip.name)">✕</button>
              </li>
            </ul>
            <span v-if="answer" data-activity-summary class="text-muted-foreground text-xs">{{ summary }}</span>
          </div>
          <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
          <p v-else-if="answer === null" class="text-muted-foreground text-sm">Reading every draft…</p>
          <template v-else>
            <p v-for="(note, index) in answer.notes" :key="index" class="text-muted-foreground text-sm">{{ note }}</p>
            <ActivityRows v-if="answer.rows.length" :rows="answer.rows" :cards="narrow" />
            <p v-else-if="!answer.notes.length" class="text-muted-foreground text-sm">No draft matches these filters.</p>
          </template>
          <p class="text-muted-foreground text-xs">Read only. Nothing here re-runs a review or the gate; run them from the draft's Steps. Stale means older than the draft file.</p>
        </section>
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
