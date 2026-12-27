<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";

import type { StyleFinding as Group } from "@/api/generated/draft/style";
import { SAVE_FIRST, unsaved } from "@/carry/labels";
import { dismissalSays, useDismissals } from "@/cards/style/dismissals";
import DismissForm from "@/cards/style/DismissForm.vue";
import StyleSummary from "@/cards/style/StyleSummary.vue";
import ShowInDraft from "@/checks/ShowInDraft.vue";
import { Button } from "@/components/ui/button";
import { type Choice, type StyleFinding, styleFindings } from "@/editor/findings";
import { ageOf } from "@/landing/age";
import { timeOf } from "@/lib/day";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";
import RunOutcome from "@/versions/RunOutcome.vue";
import { WAIT } from "@/versions/runs";

import { type Excerpt, excerptOf } from "./excerpt";
import { CHECK_FIRST, useStyles } from "./styles";

interface Row {
  card: StyleFinding;
  excerpt: Excerpt | null;
  // The core's id for all of its places, where it fixes them together.
  every: { id: string; places: number } | null;
}

const props = defineProps<{ draft: string; onChanged?: () => void }>();
const agent = useAgentStore();
const shell = useShellStore();
const store = useStyles();
const mine = store.of(props.draft);
const root = ref<HTMLElement | null>(null);
const language = ref(mine.checked?.language ?? "");
// Text an editor kept when it was taken down, which happens as this page is put in its place.
const dirty = ref(false);

const { dismissing, reason, busy: dismissBusy, problem: refused, startDismiss, dismiss, restore } = useDismissals(
  () => props.draft,
  (id, dismissal) => {
    store.settle(props.draft, id, dismissal);
    shell.said = dismissal ? "Done: Dismiss" : "Done: Restore";
    props.onChanged?.();
  },
  () => mine.checked!.language,
);

const busy = computed(() => mine.checking || mine.fixing || dismissBusy.value);
const checked = computed(() => mine.checked);
const reports = computed(() => checked.value?.payload.drafts ?? []);
const report = computed(() => reports.value[0] ?? null);

function together(group: Group | undefined, id: string): Row["every"] {
  if (group?.repair !== "edit") return null;
  const places = group.occurrences.filter((each) => !each.dismissed && each.fix?.edits.length === 1);
  return places.length > 1 && places[0]!.id === id ? { id: group.id, places: places.length } : null;
}

const rows = computed<Row[]>(() => {
  if (!checked.value) return [];
  const { payload, text } = checked.value;
  const groups = reports.value.flatMap((each) => each.findings);
  return styleFindings(payload, text)
    .sort((one, other) => one.line - other.line)
    .map((card) => ({ card, excerpt: excerptOf(card, text), every: together(groups.find((group) => group.occurrences.some((each) => each.id === card.id)), card.id) }));
});
const live = computed(() => rows.value.filter((row) => !row.card.dismissed));
const dismissed = computed(() => rows.value.filter((row) => row.card.dismissed));
const lapsed = computed(() => report.value?.lapsed ?? []);
const warnings = computed(() => [...(checked.value?.payload.warnings ?? []), ...(report.value?.profile_warnings ?? [])]);
const fixWhy = computed(() => (busy.value ? "style-waits" : dirty.value ? "style-unsaved" : mine.old ? "style-outdated" : undefined));

async function reload(): Promise<void> {
  await store.compare(props.draft);
}
onMounted(() => {
  dirty.value = unsaved(props.draft);
  void reload();
});
// It may write the draft in a turn that ends with no gate.
watch(() => agent.running, (runs) => !runs && void reload());
defineExpose({ reload });

// Never taken from where the person moved it: the button pressed went with its row, or was off while it waited.
async function focusOn(...selectors: string[]): Promise<void> {
  await nextTick();
  const at = document.activeElement!;
  if (at !== document.body && !at.matches(":disabled") && !at.closest("[data-confirm-write]")) return;
  const found = selectors.map((selector) => root.value?.querySelector<HTMLElement>(selector)).find(Boolean);
  found?.focus();
}

async function check(): Promise<void> {
  if (busy.value) return;
  await store.check(props.draft, language.value.trim());
}

async function fix(id: string, choice: Choice | null): Promise<void> {
  const with_ = choice?.replacement ? { with_: choice.replacement } : {};
  const fixed = await store.fix(props.draft, { id, ...with_ });
  if (fixed) props.onChanged?.();
  await focusOn(...(fixed || mine.old ? [] : [`[data-style-finding="${id}"] button`]), "[data-style-check]");
}

async function openReason(card: StyleFinding): Promise<void> {
  startDismiss(card);
  await nextTick();
  root.value!.querySelector<HTMLElement>(`[data-style-finding="${card.id}"] input`)!.focus();
}

async function closeReason(card: StyleFinding): Promise<void> {
  dismissing.value = null;
  await focusOn(`[data-style-finding="${card.id}"] [data-dismiss]`);
}

async function act(card: { id: string }, where: string, write: () => Promise<boolean>): Promise<void> {
  shell.said = "";
  const list = [...root.value!.querySelectorAll<HTMLElement>(`${where} [data-style-finding]`)].map((each) => each.dataset.styleFinding);
  const next = list[list.indexOf(card.id) + 1];
  const row = `[data-style-finding="${(await write()) ? next : card.id}"]`;
  await focusOn(`${row} [data-dismiss], ${row} [data-restore], ${row} button`, "[data-style-check]");
}
</script>

<template>
  <div ref="root" class="flex flex-col gap-3" :aria-busy="busy || undefined">
    <div class="flex flex-wrap items-center gap-2">
      <p data-style-ran class="me-auto">
        <template v-if="checked"><span :title="timeOf(checked.at)">Checked {{ ageOf(checked.at) }}</span><template v-if="report?.language">{{ ` as ${report.language}` }}</template>.<template v-if="report && !report.language"> No language is set, so its own spelling rules were not checked.<template v-if="report.proposed_language"> It reads as {{ report.proposed_language.language }}.</template></template></template>
        <template v-else>Not checked yet.</template>
      </p>
      <span v-if="mine.old" data-style-old class="text-xs text-amber-700 dark:text-amber-300">older than the draft</span>
      <Button data-style-check size="sm" :variant="checked && !mine.old ? 'outline' : 'default'" class="aria-disabled:opacity-50" :aria-disabled="busy || undefined" :aria-describedby="busy && !mine.checking ? 'style-waits' : undefined" @click="check">{{ mine.checking ? "Checking…" : checked ? "Check again" : "Check" }}</Button>
    </div>
    <RunOutcome :problem="mine.problem" :words="mine.words" />
    <p v-for="warning in warnings" :key="warning" data-style-warning class="text-amber-800 dark:text-amber-300">{{ warning }}</p>
    <p v-if="busy && !mine.checking" id="style-waits" class="text-muted-foreground text-xs">{{ WAIT }}</p>
    <p v-else-if="busy && checked" id="style-waits" class="text-muted-foreground text-xs">Wait for the check to finish.</p>
    <p v-if="dirty && live.length" id="style-unsaved" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</p>
    <p v-else-if="mine.old && live.length" id="style-outdated" class="text-muted-foreground text-xs">{{ CHECK_FIRST }}</p>
    <p v-if="report && !live.length" data-style-none>No findings.</p>
    <ul v-if="live.length" data-style-findings aria-label="Findings" class="divide-y rounded-md border">
      <li v-for="{ card, excerpt, every } in live" :key="card.id" :data-style-finding="card.id" class="flex flex-col gap-1.5 p-3">
        <p class="flex items-center gap-2 text-xs"><StyleSummary :row="{ id: card.id, line: card.line, worst: 0, finding: card }" /></p>
        <p>{{ card.message }}</p>
        <blockquote v-if="excerpt" class="text-muted-foreground border-s-2 ps-3 break-words">{{ excerpt.before }}<mark v-if="excerpt.match" class="bg-rejected text-rejected-foreground rounded-xs">{{ excerpt.match }}</mark>{{ excerpt.after }}</blockquote>
        <div v-if="dismissing === card.id" class="text-xs"><DismissForm v-model="reason" :busy="busy" waits="style-waits" @dismiss="act(card, '[data-style-findings]', () => dismiss(card))" @cancel="closeReason(card)" /></div>
        <div v-else class="flex flex-wrap gap-2">
          <Button v-for="choice in card.choices" :key="choice.label" data-fix size="sm" :disabled="fixWhy !== undefined" :aria-describedby="fixWhy" @click="fix(card.id, card.choices!.length > 1 ? choice : null)">{{ choice.label }}</Button>
          <Button v-if="every" data-fix-all size="sm" variant="outline" :disabled="fixWhy !== undefined" :aria-describedby="fixWhy" @click="fix(every.id, null)">Fix all {{ every.places }} places</Button>
          <Button data-dismiss size="sm" variant="outline" :disabled="busy" :aria-describedby="busy ? 'style-waits' : undefined" @click="openReason(card)">Dismiss…</Button>
          <ShowInDraft v-if="card.line > 0" :line="card.line" />
        </div>
        <p v-if="refused?.id === card.id" role="alert" class="text-destructive">{{ refused.text }}</p>
      </li>
    </ul>
    <p v-if="report?.silenced" class="text-muted-foreground">{{ report.silenced === 1 ? "1 style finding not shown: your preferences hide it." : `${report.silenced} style findings not shown: your preferences hide them.` }}</p>
    <details v-if="dismissed.length || lapsed.length" data-style-dismissed>
      <summary class="text-muted-foreground w-fit cursor-pointer">Dismissed ({{ dismissed.length + lapsed.length }})</summary>
      <ul aria-label="Dismissed findings" class="mt-2 divide-y rounded-md border">
        <li v-for="{ card, excerpt } in dismissed" :key="card.id" :data-style-finding="card.id" class="flex flex-col items-start gap-1.5 p-3">
          <p class="flex w-full items-center gap-2 text-xs"><StyleSummary :row="{ id: card.id, line: card.line, worst: 0, finding: card }" /></p>
          <p>{{ card.message }}</p>
          <blockquote v-if="excerpt" class="text-muted-foreground border-s-2 ps-3 break-words">{{ excerpt.before }}{{ excerpt.match }}{{ excerpt.after }}</blockquote>
          <p class="text-muted-foreground text-xs">{{ dismissalSays(card.dismissed!) }}</p>
          <Button data-restore size="sm" variant="outline" :disabled="busy" :aria-describedby="busy ? 'style-waits' : undefined" @click="act(card, '[data-style-dismissed]', () => restore(card))">Restore</Button>
          <p v-if="refused?.id === card.id" role="alert" class="text-destructive">{{ refused.text }}</p>
        </li>
        <li v-for="row in lapsed" :key="row.id" :data-style-finding="row.id" class="flex flex-col items-start gap-1.5 p-3">
          <p>{{ row.sentence }}</p>
          <p class="text-muted-foreground text-xs">{{ ` no longer in the draft · ${dismissalSays(row)} ` }}</p>
          <Button data-restore size="sm" variant="outline" :disabled="busy" :aria-describedby="busy ? 'style-waits' : undefined" @click="act(row, '[data-style-dismissed]', () => restore({ id: row.id }))">Restore</Button>
          <p v-if="refused?.id === row.id" role="alert" class="text-destructive">{{ refused.text }}</p>
        </li>
      </ul>
    </details>
    <details data-style-more>
      <summary class="text-muted-foreground w-fit cursor-pointer">More</summary>
      <label class="mt-2 flex max-w-xs flex-col gap-1">
        Check in another language
        <input v-model="language" data-style-language type="text" placeholder="en-GB" class="border-input bg-background h-9 rounded-md border px-2" @keydown.enter="check">
        <span class="text-muted-foreground text-xs">For this page's checks only. Scope holds the draft's own language.</span>
      </label>
    </details>
  </div>
</template>
