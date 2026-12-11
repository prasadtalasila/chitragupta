<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import { Refusal } from "@/api/client";
import type { DossierDiscoverPayload } from "@/api/generated/draft/dossier/discover";
import { writeProblem } from "@/api/problems";
import { getAnswer } from "@/api/usage";
import { plural } from "@/paper/labels";

import { queryOf, type UsageAsk } from "./ask";
import { GO } from "./parts";

type Field = "paper" | "draft" | "topic" | "verdict" | "q" | "group";

const props = defineProps<{ ask: UsageAsk }>();
const route = useRoute();
const router = useRouter();
const answer = ref<DossierDiscoverPayload | null>(null);
const problem = ref<string | null>(null);
const missing = ref<string | null>(null);
let asked = 0;

const LAYOUTS = {
  paper: defineAsyncComponent(() => import("./PaperLayout.vue")),
  draft: defineAsyncComponent(() => import("./DraftLayout.vue")),
  contested: defineAsyncComponent(() => import("./ContestedLayout.vue")),
  find: defineAsyncComponent(() => import("./FindLayout.vue")),
} as Record<string, ReturnType<typeof defineAsyncComponent>>;
const TopicLayout = defineAsyncComponent(() => import("./TopicLayout.vue"));
const TOPICAL = ["topic", "topics"];

const FIELDS: readonly { name: Field; label: string; blank: string | null }[] = [
  { name: "paper", label: "Paper", blank: "all" },
  { name: "draft", label: "Draft", blank: "all" },
  { name: "topic", label: "Topic", blank: "all" },
  { name: "verdict", label: "Verdict", blank: "any" },
  { name: "q", label: "Text", blank: null },
  { name: "group", label: "Group by", blank: null },
];

const chips = computed(() => {
  const all = FIELDS.map((field) => {
    const echoed = field.name === "group" ? answer.value?.group_by : undefined;
    return { ...field, value: props.ask[field.name] ?? echoed ?? field.blank, set: Boolean(props.ask[field.name]) };
  }).filter((chip) => chip.value !== null);
  return [...all.filter((chip) => chip.set), ...all.filter((chip) => !chip.set)];
});

const usage = computed(() => new URLSearchParams(queryOf(props.ask, true)).toString());

const summary = computed(() => {
  const found = answer.value!;
  const counts = `${plural(found.summary.drafts, "draft")} · ${found.summary.kept} kept · ${found.summary.rejected} rejected · ${plural(found.summary.citations, "citation")}`;
  return found.truncated ? `${counts} · showing ${found.rows.length} of ${found.total}` : counts;
});

function drop(name: Field): void {
  void router.replace({ path: route.path, query: queryOf({ ...props.ask, [name]: undefined }, true) });
}

async function load(ask: UsageAsk): Promise<void> {
  const mine = ++asked;
  answer.value = null;
  problem.value = null;
  missing.value = null;
  try {
    const found = await getAnswer(ask);
    if (mine === asked) answer.value = found;
  } catch (error) {
    if (mine !== asked) return;
    if (error instanceof Refusal && error.refusal?.reason === "not_found") missing.value = error.refusal.message;
    else problem.value = writeProblem(error);
  }
}

watch(() => props.ask, (ask) => void load(ask), { immediate: true });
</script>

<template>
  <section data-usage-results class="flex min-w-0 flex-col gap-4" :aria-busy="(answer === null && problem === null && missing === null) || undefined">
    <div class="flex flex-wrap items-center gap-2">
      <RouterLink :to="{ path: route.path, query: queryOf(ask, false) }" :class="GO">← Discover</RouterLink>
      <h2 class="text-sm font-semibold">Usage</h2>
      <ul class="flex flex-wrap items-center gap-1.5" aria-label="Filters">
        <li v-for="chip in chips" :key="chip.name" data-chip class="bg-muted/50 inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs">
          {{ chip.label }}: {{ chip.value }}
          <button v-if="chip.set" type="button" class="hover:text-foreground text-muted-foreground rounded-full px-0.5" :aria-label="`Remove the ${chip.label.toLowerCase()} filter`" @click="drop(chip.name)">✕</button>
        </li>
      </ul>
      <span v-if="answer" data-usage-summary class="text-muted-foreground text-xs">{{ summary }}</span>
    </div>
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <p v-else-if="missing !== null" data-usage-missing class="text-muted-foreground text-sm break-words">{{ missing }}</p>
    <p v-else-if="answer === null" class="text-muted-foreground text-sm">Asking the dossiers…</p>
    <template v-else>
      <p v-if="answer.gaps.length" role="status" class="text-muted-foreground text-sm">{{ plural(answer.gaps.length, "dossier block") }} could not be read</p>
      <p v-for="(note, index) in answer.notes" :key="index" class="text-muted-foreground text-sm">{{ note }}</p>
      <TopicLayout v-if="TOPICAL.includes(answer.view)" :answer="answer" :usage="usage" :ask="ask" />
      <component :is="LAYOUTS[answer.view]" v-else :answer="answer" :usage="usage" />
    </template>
  </section>
</template>
