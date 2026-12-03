<script setup lang="ts">
import { ChevronDown, CircleAlert, CircleCheck } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref, watch } from "vue";

import { noticeOf } from "@/agent/problems";
import { listDrafts } from "@/api/drafts";
import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import DraftChoices from "./DraftChoices.vue";

// Loaded on first open, to keep it out of the initial JS (the 150 KB budget).
const RollbackDialog = defineAsyncComponent(() => import("./RollbackDialog.vue"));

const MARKS = { pass: "the citation gate passes", fail: "the citation gate fails", unchecked: "not gated yet" } as const;

// `inline` draws the choices in place, as the narrow menu sheet does; otherwise they open in a popover.
const props = defineProps<{ inline?: boolean }>();
const agent = useAgentStore();
const shell = useShellStore();
const listed = ref<DossierEntry[]>([]);
const listing = ref<string | null>(null);
const open = ref(false);
const dialogLoaded = ref(false);
const trigger = ref<InstanceType<typeof Button> | null>(null);
const choices = ref<InstanceType<typeof DraftChoices> | null>(null);
let rollbackAsked = false;

const binding = computed(() => agent.session?.binding ?? null);
const bound = computed(() => binding.value?.draft ?? null);
// Only dossier drafts are listed; a bound draft the list lacks is named by its file, never added to it.
const named = computed(() => {
  if (!bound.value) return "No draft: reading only";
  return listed.value.find((entry) => entry.draft === bound.value)?.title ?? bound.value.split("/").pop();
});

async function load(): Promise<void> {
  listing.value = "Listing the drafts…";
  try {
    const payload = await listDrafts();
    listed.value = payload.dossiers.filter((entry) => entry.draft !== null);
    listing.value = null;
  } catch (error) {
    listing.value = `The drafts could not be listed: ${noticeOf(error)}`;
  }
}

watch(bound, (draft) => (draft || props.inline) && void load(), { immediate: true });
watch(open, (now) => now && void load());

function choose(draft: string | null): void {
  open.value = false;
  if (draft !== bound.value) void agent.bind(draft);
}

function openRollback(): void {
  dialogLoaded.value = true;
  shell.rollbackOpen = true;
}

// Opened once the popover has closed, so the popover's own focus return does not pull focus out of the dialog.
function askRollback(): void {
  if (props.inline) return openRollback();
  rollbackAsked = true;
  open.value = false;
}

function popoverClosed(event: Event): void {
  if (!rollbackAsked) return;
  rollbackAsked = false;
  event.preventDefault();
  openRollback();
}

function dialogClosed(): void {
  if (props.inline) choices.value?.focusRollback();
  else (trigger.value?.$el as HTMLElement | undefined)?.focus();
}
</script>

<template>
  <div class="relative">
    <section v-if="inline" aria-label="Draft the conversation may write">
      <DraftChoices ref="choices" :entries="listed" :chosen="bound" :listing="listing" tall @choose="choose" @rollback="askRollback" />
    </section>
    <Popover v-else v-model:open="open">
      <PopoverTrigger as-child>
        <Button ref="trigger" variant="outline" size="sm" class="max-w-64" :disabled="!agent.session">
          <span class="sr-only">Draft the conversation may write: </span>
          <span class="truncate" :title="bound ?? undefined">{{ named }}</span>
          <template v-if="binding">
            <CircleAlert v-if="binding.gate === 'fail'" data-gate="fail" aria-hidden="true" />
            <CircleCheck v-else-if="binding.gate === 'pass'" data-gate="pass" aria-hidden="true" />
            <span class="sr-only">, {{ MARKS[binding.gate] }}</span>
          </template>
          <ChevronDown aria-hidden="true" />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" class="max-h-[70vh] w-96 max-w-[calc(100vw-2rem)] overflow-y-auto p-1" @close-auto-focus="popoverClosed">
        <DraftChoices :entries="listed" :chosen="bound" :listing="listing" :tall="false" @choose="choose" @rollback="askRollback" />
      </PopoverContent>
    </Popover>
    <div
      v-if="agent.scopeNotice"
      class="bg-background absolute end-0 top-full z-40 mt-1 flex w-72 flex-col items-start gap-2 rounded-md border p-2 text-xs shadow-md"
    >
      <p role="alert">{{ agent.scopeNotice }}</p>
      <Button variant="outline" size="xs" @click="agent.scopeNotice = null">Dismiss</Button>
    </div>
    <RollbackDialog v-if="dialogLoaded" v-model:open="shell.rollbackOpen" @closed="dialogClosed" />
  </div>
</template>
