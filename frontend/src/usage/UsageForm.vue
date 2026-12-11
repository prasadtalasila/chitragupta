<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import { listDrafts } from "@/api/drafts";
import { getDraftUse } from "@/api/topics";
import { Button } from "@/components/ui/button";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { DEFAULT_LIMIT, type Group, GROUPS, type UsageAsk, type Verdict, VERDICTS } from "./ask";

const props = defineProps<{ ask: UsageAsk }>();
const emit = defineEmits<{ ask: [UsageAsk] }>();

const ledger = useLedgerTitlesStore();
const text = reactive({ paper: props.ask.paper ?? "", draft: props.ask.draft ?? "", topic: props.ask.topic ?? "", q: props.ask.q ?? "", limit: props.ask.limit === DEFAULT_LIMIT ? "" : String(props.ask.limit) });
const verdict = ref<Verdict | undefined>(props.ask.verdict);
const group = ref<Group | undefined>(props.ask.group);
const drafts = ref<string[]>([]);
const topics = ref<string[]>([]);
const papers = computed(() => Object.entries(ledger.titles));

const FIELDS = [
  { name: "paper", label: "Paper", placeholder: "All papers", hint: "Citekey or words of its title; suggests from the ledger", list: true },
  { name: "draft", label: "Draft", placeholder: "All drafts", hint: "Suggests dossier names, e.g. dt-overview/survey", list: true },
  { name: "topic", label: "Topic", placeholder: "All topics", hint: "Suggests labels from the topic set", list: true },
  { name: "q", label: "Text", placeholder: "Any wording", hint: "Words in claims, reasons and cited passages", list: false },
] as const;

function titled(name: string): string {
  return name.charAt(0).toUpperCase() + name.slice(1);
}

function submit(): void {
  const limit = Number(text.limit);
  const ask: UsageAsk = { limit: Number.isInteger(limit) && limit > 0 ? limit : DEFAULT_LIMIT, verdict: verdict.value, group: group.value };
  for (const field of FIELDS) {
    const value = text[field.name].trim();
    if (value) ask[field.name] = value;
  }
  emit("ask", ask);
}

onMounted(() => {
  void ledger.load();
  listDrafts().then((found) => (drafts.value = found.dossiers.map((entry) => entry.name)), () => undefined);
  getDraftUse().then((found) => (topics.value = found.map((row) => row.topic)), () => undefined);
});
</script>

<template>
  <form data-usage-form class="flex max-w-2xl flex-col gap-4" novalidate @submit.prevent="submit">
    <p class="text-muted-foreground text-sm">Ask how the drafts used the corpus. Every field narrows the answer; a blank field means all.</p>
    <div class="grid gap-4 sm:grid-cols-2">
      <div v-for="field in FIELDS" :key="field.name" :data-field="field.name" class="flex flex-col gap-1">
        <label :for="`usage-${field.name}`" class="text-sm font-medium">{{ field.label }}</label>
        <input
          :id="`usage-${field.name}`"
          v-model="text[field.name]"
          :list="field.list ? `usage-${field.name}-suggest` : undefined"
          :placeholder="field.placeholder"
          :aria-describedby="`usage-${field.name}-hint`"
          autocomplete="off"
          class="border-input bg-background h-9 min-w-0 rounded-md border px-2 text-sm"
        >
        <datalist v-if="field.name === 'paper'" id="usage-paper-suggest">
          <option v-for="[key, title] in papers" :key="key" :value="key" :label="title">{{ title }}</option>
        </datalist>
        <datalist v-else-if="field.list" :id="`usage-${field.name}-suggest`">
          <option v-for="name in field.name === 'draft' ? drafts : topics" :key="name" :value="name" />
        </datalist>
        <p :id="`usage-${field.name}-hint`" class="text-muted-foreground text-xs">{{ field.hint }}</p>
      </div>
    </div>
    <div class="flex flex-wrap items-center gap-2" data-segmented role="group" aria-label="Verdict">
      <span class="text-sm font-medium">Verdict</span>
      <Button type="button" size="sm" :variant="verdict ? 'outline' : 'default'" :aria-pressed="!verdict" @click="verdict = undefined">Any</Button>
      <Button v-for="name in VERDICTS" :key="name" type="button" size="sm" :variant="verdict === name ? 'default' : 'outline'" :aria-pressed="verdict === name" @click="verdict = name">{{ titled(name) }}</Button>
    </div>
    <div class="flex flex-wrap items-center gap-2" data-segmented role="group" aria-label="Group by">
      <span class="text-sm font-medium">Group by</span>
      <Button v-for="name in GROUPS" :key="name" type="button" size="sm" :variant="group === name ? 'default' : 'outline'" :aria-pressed="group === name" @click="group = group === name ? undefined : name">{{ titled(name) }}</Button>
    </div>
    <div data-field="limit" class="flex flex-col gap-1">
      <label for="usage-limit" class="text-sm font-medium">Limit</label>
      <input id="usage-limit" v-model="text.limit" inputmode="numeric" :placeholder="String(DEFAULT_LIMIT)" class="border-input bg-background h-9 w-24 rounded-md border px-2 text-sm">
    </div>
    <div class="flex flex-wrap items-center gap-3">
      <Button type="submit">Discover</Button>
      <span class="text-muted-foreground text-xs">Runs draft dossier discover and shows the answer here</span>
    </div>
  </form>
</template>
