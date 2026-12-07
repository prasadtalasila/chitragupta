<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { useRoute } from "vue-router";

import { noticeOf } from "@/agent/problems";
import { listDrafts } from "@/api/drafts";
import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import type { PickTargetsAnswer } from "@/api/generated/api/pick-targets";
import { digestOf, getPickTargets, postPick } from "@/api/picks";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import DraftTree from "@/landing/DraftTree.vue";
import { GENRES } from "@/landing/genres";
import { useAgentStore } from "@/stores/agent";
import { logged } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { defaultDraft, lastSection, preselected, remember, saidOf } from "./pick";

const props = defineProps<{ citekey: string; index: number; text: string }>();
const route = useRoute();
const agent = useAgentStore();
const shell = useShellStore();

const open = ref(false);
const step = ref<"draft" | "section">("draft");
const entries = ref<DossierEntry[]>([]);
const loose = ref<string[]>([]);
const draft = ref<string | null>(null);
const answer = ref<PickTargetsAnswer | null>(null);
const heading = ref<string | null>(null);
const problem = ref<string | null>(null);
const busy = ref(false);
const sections = ref<HTMLElement | null>(null);

// Both read only on the section step, which a draft's targets open.
const targets = computed(() => answer.value!.targets!);
const last = computed(() => lastSection(draft.value!));
const titleOf = (path: string) => entries.value.find((entry) => entry.draft === path)?.title ?? path.split("/").pop()!;

async function opened(now: boolean): Promise<void> {
  if (!now) return;
  step.value = "draft";
  problem.value = null;
  const screen = route.name === "draft" ? String(route.params.draft) : null;
  draft.value = defaultDraft(screen, agent.session?.binding?.draft ?? null);
  try {
    const [listed, found] = await Promise.all([listDrafts(), getPickTargets(null)]);
    entries.value = listed.dossiers.filter((entry) => entry.draft !== null);
    loose.value = found.undossiered;
  } catch (error) {
    problem.value = `The drafts could not be listed: ${noticeOf(error)}`;
  }
}

async function next(): Promise<void> {
  problem.value = null;
  busy.value = true;
  try {
    answer.value = await getPickTargets(draft.value);
    heading.value = preselected(answer.value.targets!.sections, last.value);
    step.value = "section";
    await nextTick();
    sections.value?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus();
  } catch (error) {
    problem.value = noticeOf(error);
  } finally {
    busy.value = false;
  }
}

function choose(path: string): void {
  draft.value = path;
  void next();
}

async function createDossier(): Promise<void> {
  const genre = { name: "genre", label: "Genre", required: true, choices: GENRES.map((found) => found.id) };
  const made = await confirmThen("/api/draft/dossier/init", { draft: draft.value }, { action: "Create the dossier", field: genre }).catch((error: unknown) => {
    problem.value = noticeOf(error);
    return null;
  });
  if (made) await next();
}

function move(by: number): void {
  const found = targets.value!.sections;
  const at = found.findIndex((section) => section.heading === heading.value);
  heading.value = found[Math.min(found.length - 1, Math.max(0, at + by))]!.heading;
  void nextTick(() => sections.value?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus());
}

async function pick(): Promise<void> {
  if (busy.value) return;
  busy.value = true;
  problem.value = null;
  const chosen = { draft: draft.value!, heading: heading.value! };
  try {
    const digest = await digestOf(props.text);
    const picked = await logged("draft dossier pick", postPick({ ...chosen, citekey: props.citekey, passage: props.index, digest, expect: answer.value!.expect! }));
    remember(chosen.draft, chosen.heading);
    shell.picked = { ...shell.picked, [`${props.citekey}#${props.index}`]: saidOf(picked) };
    const where = picked.added ? `Picked into §${picked.section} ${picked.heading} · ${picked.outline.split("/").pop()}` : saidOf(picked);
    shell.toast = { text: where, action: "Open outline", to: `/draft/${picked.draft}?step=outline` };
    open.value = false;
  } catch (error) {
    problem.value = noticeOf(error);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <Popover v-model:open="open" @update:open="opened">
    <PopoverTrigger as-child>
      <Button variant="outline" size="sm" aria-haspopup="dialog">Pick ▾</Button>
    </PopoverTrigger>
    <PopoverContent class="flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2 text-sm" align="start" data-pick>
      <p class="text-muted-foreground text-xs"><span :aria-current="step === 'draft' ? 'step' : undefined">1 Draft</span> ▸ <span :aria-current="step === 'section' ? 'step' : undefined">2 Section</span></p>
      <template v-if="step === 'draft'">
        <h3 class="font-semibold">Pick for which draft?</h3>
        <Button v-if="draft" variant="secondary" size="sm" class="h-auto justify-start py-1 text-start" data-pick-default @click="next">
          {{ titleOf(draft) }}<span v-if="lastSection(draft)" class="text-muted-foreground ms-1 text-xs">last picked into {{ lastSection(draft) }}</span>
        </Button>
        <div class="max-h-64 overflow-y-auto">
          <DraftTree :entries="entries" mode="choose" :chosen="draft" label="Drafts to pick into" @choose="choose" />
          <template v-if="loose.length">
            <p class="text-muted-foreground mt-2 text-xs font-semibold">Files with no dossier</p>
            <Button v-for="path in loose" :key="path" variant="ghost" size="sm" class="w-full justify-start" @click="choose(path)">{{ path.split("/").pop() }}</Button>
          </template>
        </div>
      </template>
      <template v-else>
        <div class="flex items-center gap-2">
          <Button variant="ghost" size="sm" @click="step = 'draft'">◂ Drafts</Button>
          <span class="font-semibold">{{ titleOf(targets.draft) }}</span>
        </div>
        <div v-if="!targets.dossier" role="alert" class="flex flex-col gap-2 rounded-md border p-2">
          <p>No dossier for {{ targets.draft.split("/").pop() }}. Create one first; the pick waits here.</p>
          <Button size="sm" @click="createDossier">Create dossier…</Button>
        </div>
        <template v-else>
          <p v-if="!targets.outline_exists && targets.draft_exists" class="rounded-md border p-2 text-xs">No outline.md yet: this pick creates it from the draft's headings.</p>
          <p v-if="!targets.sections.length">There is no outline and no draft to build one from.</p>
          <ul v-else ref="sections" role="listbox" aria-label="Sections" class="flex max-h-64 flex-col overflow-y-auto" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.enter.prevent="pick">
            <li
              v-for="section in targets.sections"
              :key="section.heading"
              role="option"
              :aria-selected="section.heading === heading"
              :tabindex="section.heading === heading ? 0 : -1"
              class="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1"
              :class="section.heading === heading && 'bg-accent'"
              @click="heading = section.heading"
            >
              <span class="text-muted-foreground text-xs">§{{ section.number }}</span>
              <span class="flex-1">{{ section.heading }}</span>
              <span v-if="section.heading === last" class="text-xs">last used</span>
              <span v-if="section.picks" class="text-muted-foreground text-xs">{{ section.picks }} pick{{ section.picks === 1 ? "" : "s" }}</span>
            </li>
          </ul>
        </template>
      </template>
      <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
      <div class="flex justify-end gap-2">
        <Button variant="outline" size="sm" @click="open = false">Cancel</Button>
        <Button v-if="step === 'draft'" size="sm" :disabled="!draft || busy" @click="next">Next ▸</Button>
        <Button v-else size="sm" data-pick-go :disabled="!heading || busy || !targets.dossier" @click="pick">Pick</Button>
      </div>
    </PopoverContent>
  </Popover>
</template>
