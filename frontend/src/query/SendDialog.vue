<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import { listDrafts } from "@/api/drafts";
import type { PickTargetsAnswer } from "@/api/generated/api/pick-targets";
import type { QuerySent } from "@/api/generated/api/query-sent";
import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { getPickTargets } from "@/api/picks";
import { writeProblem } from "@/api/problems";
import { sendQuery } from "@/api/sendQuery";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { bufferKey, buffers } from "@/editor/buffers";
import { draftUrl, keyOf } from "@/lib/draftUrls";
import { readItem, storageOf, writeItem } from "@/lib/storage";
import { OUTLINE_MD } from "@/outline/folds";
import { UNSAVED } from "@/outline/useOutline";
import { useConsoleStore } from "@/stores/console";
import { useDraftTitlesStore } from "@/stores/draftTitles";
import { useQueryStore } from "@/stores/query";
import { useShellStore } from "@/stores/shell";
import { LAST_DRAFT_KEY } from "@/workspace/modes";

const emit = defineEmits<{ close: [] }>();
const query = useQueryStore();
const titles = useDraftTitlesStore();
const shell = useShellStore();
const local = storageOf(window, "localStorage");

const drafts = ref<string[] | null>(null);
const draft = ref("");
const targets = ref<PickTargetsAnswer | null>(null);
const heading = ref("");
const lines = ref<QuerySent | null>(null);
const problem = ref<string | null>(null);
const busy = ref(false);
// Only the last choice's answer is shown.
let latest = 0;
let listed: DossierEntry[] = [];

const alone = !query.ticked.size;
const sections = computed(() => targets.value?.targets?.sections ?? []);
const unsaved = computed(() => buffers.has(bufferKey(draft.value, OUTLINE_MD)));
const empty = computed(() => lines.value !== null && !lines.value.queries.length && !lines.value.picks.length);

async function latestOf<T>(call: () => Promise<T>, done: (answer: T) => void): Promise<void> {
  latest += 1;
  const mine = latest;
  lines.value = null;
  problem.value = null;
  try {
    const answer = await call();
    if (mine === latest) done(answer);
  } catch (error) {
    if (mine === latest) problem.value = writeProblem(error);
  }
}

function send(apply: boolean): Promise<QuerySent> {
  const refs = alone ? [] : query.chosenRefs();
  return sendQuery({ query: query.result!.query, refs, draft: draft.value, heading: heading.value, expect: targets.value!.expect!, apply });
}

async function chooseDraft(chosen: string): Promise<void> {
  draft.value = chosen;
  heading.value = "";
  targets.value = null;
  if (!chosen) return;
  writeItem(local, LAST_DRAFT_KEY, chosen);
  await latestOf(() => getPickTargets(chosen), (answer) => (targets.value = answer));
}

async function chooseSection(chosen: string): Promise<void> {
  heading.value = chosen;
  // The outline is read again, so choosing a section after a refusal shows it as it is now.
  await latestOf(async () => {
    targets.value = await getPickTargets(draft.value);
    return send(false);
  }, (answer) => (lines.value = answer));
}

async function confirm(): Promise<void> {
  busy.value = true;
  const what = `send a query to ${heading.value}`;
  try {
    const sent = await send(true);
    useConsoleStore().webapp(what, [...sent.queries, ...sent.picks].join("\n"));
    const number = sections.value.find((section) => section.heading === heading.value)!.number;
    shell.toast = { text: `Added to §${number} ${heading.value}`, action: "Open outline", to: `${draftUrl(keyOf(draft.value, listed)!)}?step=outline&retrieval=open` };
    emit("close");
  } catch (error) {
    problem.value = writeProblem(error);
    lines.value = null;
  }
  busy.value = false;
}

onMounted(() =>
  latestOf(listDrafts, ({ dossiers }) => {
    listed = dossiers;
    titles.remember(dossiers);
    drafts.value = dossiers.flatMap((entry) => (entry.draft && !entry.draft_missing ? [entry.draft] : []));
    const last = readItem(local, LAST_DRAFT_KEY);
    if (last && drafts.value.includes(last)) void chooseDraft(last);
  }),
);
</script>

<template>
  <Dialog open @update:open="emit('close')">
    <DialogContent data-send-dialog>
      <DialogHeader>
        <DialogTitle>Send to section</DialogTitle>
        <DialogDescription>Adds the query and the ticked passages to a section of a draft's outline. It only adds lines, and never writes a claim.</DialogDescription>
      </DialogHeader>
      <p v-if="alone" class="text-sm">Nothing in this result can be picked, so the query is sent alone.</p>
      <p v-if="drafts?.length === 0" class="text-sm">No draft has a dossier yet. Start one from Home.</p>
      <div v-else class="grid grid-cols-[auto_1fr] items-center gap-2 text-sm">
        <label for="send-draft">Draft</label>
        <select id="send-draft" name="draft" :value="draft" class="border-input bg-background h-9 min-w-0 rounded-md border px-2" @change="chooseDraft(($event.target as HTMLSelectElement).value)">
          <option value="">Choose a draft</option>
          <option v-for="found in drafts ?? []" :key="found" :value="found">{{ titles.titleOf(found) }}</option>
        </select>
        <label for="send-section">Section</label>
        <select id="send-section" name="section" :value="heading" :disabled="!sections.length" class="border-input bg-background h-9 min-w-0 rounded-md border px-2" @change="chooseSection(($event.target as HTMLSelectElement).value)">
          <option value="" disabled>Choose a section</option>
          <option v-for="section in sections" :key="section.number" :value="section.heading">{{ section.heading }}</option>
        </select>
      </div>
      <p v-if="unsaved" class="text-sm">{{ UNSAVED }}</p>
      <p v-if="problem !== null" role="alert" class="text-sm">{{ problem }}</p>
      <template v-if="lines !== null">
        <p v-if="empty" role="status" class="text-sm">Already there. Nothing would be added.</p>
        <div v-else data-send-lines tabindex="0" role="group" aria-label="Lines to add" class="bg-muted/50 flex max-h-60 min-w-0 flex-col gap-1 overflow-y-auto rounded-md p-3 text-xs">
          <p class="text-muted-foreground font-semibold">Will be added to {{ OUTLINE_MD }}</p>
          <template v-for="[label, added] in [['queries:', lines.queries], ['picks:', lines.picks]] as const" :key="label">
            {{ " " }}<template v-if="added.length">
              <p class="font-semibold">{{ label }}</p>
              <p v-for="line in added" :key="line" class="font-mono break-words"> {{ line }}</p>
            </template>
          </template>
        </div>
        <p v-if="lines.skeleton" class="text-muted-foreground text-xs">There is no outline yet, so it is built from the draft's headings first.</p>
      </template>
      <DialogFooter>
        <DialogClose as-child>
          <Button variant="outline">Cancel</Button>
        </DialogClose>
        <Button :disabled="lines === null || empty || unsaved || busy" @click="confirm">Send</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
