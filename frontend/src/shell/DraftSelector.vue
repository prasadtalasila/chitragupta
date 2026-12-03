<script setup lang="ts">
import { ChevronDown, CircleAlert, CircleCheck } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { listDrafts } from "@/api/drafts";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

// Loaded on first open, to keep it out of the initial JS (the 150 KB budget).
const RollbackDialog = defineAsyncComponent(() => import("./RollbackDialog.vue"));

const READING = "read";
const MARKS = { pass: "the citation gate passes", fail: "the citation gate fails", unchecked: "not gated yet" } as const;

const agent = useAgentStore();
const shell = useShellStore();
const listed = ref<string[]>([]);
const listing = ref<string | null>(null);
const dialogLoaded = ref(false);
const trigger = ref<InstanceType<typeof Button> | null>(null);
let rollbackAsked = false;

const binding = computed(() => agent.session?.binding ?? null);
const choices = computed(() => {
  const bound = binding.value?.draft;
  return bound && !listed.value.includes(bound) ? [...listed.value, bound] : listed.value;
});

async function load(open: boolean): Promise<void> {
  if (!open) return;
  listing.value = "Listing the drafts…";
  try {
    const payload = await listDrafts();
    listed.value = payload.dossiers.flatMap((entry) => (entry.draft === null ? [] : [entry.draft]));
    listing.value = null;
  } catch (error) {
    listing.value = `The drafts could not be listed: ${noticeOf(error)}`;
  }
}

function choose(value: unknown): void {
  const draft = value === READING ? null : String(value);
  if (draft !== (binding.value?.draft ?? null)) void agent.bind(draft);
}

// Opened once the menu has closed, so the menu's own focus return does not pull focus out of the dialog.
function askRollback(): void {
  rollbackAsked = true;
}

function menuClosed(event: Event): void {
  if (!rollbackAsked) return;
  rollbackAsked = false;
  event.preventDefault();
  dialogLoaded.value = true;
  shell.rollbackOpen = true;
}

function dialogClosed(): void {
  (trigger.value?.$el as HTMLElement | undefined)?.focus();
}
</script>

<template>
  <div class="relative">
    <DropdownMenu :modal="false" @update:open="load">
      <DropdownMenuTrigger as-child>
        <Button ref="trigger" variant="outline" size="sm" class="max-w-64" :disabled="!agent.session">
          <span class="sr-only">Draft the conversation may write: </span>
          <span class="truncate">{{ binding?.draft ?? "No draft: reading only" }}</span>
          <template v-if="binding">
            <CircleAlert v-if="binding.gate === 'fail'" data-gate="fail" aria-hidden="true" />
            <CircleCheck v-else-if="binding.gate === 'pass'" data-gate="pass" aria-hidden="true" />
            <span class="sr-only">, {{ MARKS[binding.gate] }}</span>
          </template>
          <ChevronDown aria-hidden="true" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" class="w-80 max-w-[calc(100vw-2rem)]" @close-auto-focus="menuClosed">
        <DropdownMenuRadioGroup :model-value="binding?.draft ?? READING" @update:model-value="choose">
          <DropdownMenuRadioItem :value="READING">No draft: reading only</DropdownMenuRadioItem>
          <DropdownMenuRadioItem v-for="draft in choices" :key="draft" :value="draft" class="break-all">
            {{ draft }}
          </DropdownMenuRadioItem>
        </DropdownMenuRadioGroup>
        <p v-if="listing" role="status" class="text-muted-foreground px-2 py-1.5 text-xs">{{ listing }}</p>
        <template v-if="binding">
          <DropdownMenuSeparator />
          <DropdownMenuItem @select="askRollback">Roll back…</DropdownMenuItem>
        </template>
      </DropdownMenuContent>
    </DropdownMenu>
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
