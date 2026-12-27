<script setup lang="ts">
import { computed, ref } from "vue";

import { listCarries, undoCarry } from "@/api/carry";
import type { CarryListed } from "@/api/generated/api/carry-list";
import { loadProblem, writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useCarryStore } from "@/stores/carry";
import { useConsoleStore } from "@/stores/console";

import { nameOf, placed, SAVE_FIRST, undoneText, unsaved } from "./labels";
import { placementNotes } from "./unplaced";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const props = defineProps<{ draft: string }>();
const emit = defineEmits<{ changed: [] }>();
const carries = ref<CarryListed[] | null>(null);
const unfinished = ref<readonly string[]>([]);
const problem = ref("");
const refused = ref("");
const chosen = ref<string | null>(null);
const busy = ref<string | null>(null);
const warned = ref<readonly string[]>([]);
// Undo writes the draft from disk, so text kept unsaved in the editor would be lost under it.
const blocked = computed(() => (unsaved(props.draft) ? SAVE_FIRST : null));

const selected = computed(() => carries.value?.find((found) => found.id === chosen.value && found.readable) ?? null);

async function load(): Promise<void> {
  try {
    ({ carries: carries.value, unfinished: unfinished.value } = await listCarries(props.draft));
    if (!selected.value) chosen.value = carries.value[0]?.id ?? null;
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? "The server is not answering.";
  }
}
void load();

// The record's own local time, as the carry wrote it.
function when(at: string): string {
  const found = /^\d{4}-(\d{2})-(\d{2})T(\d{2}:\d{2})/.exec(at);
  if (!found) return at;
  const [, month, day, time] = found;
  return `${Number(day)} ${MONTHS[Number(month) - 1]} ${time}`;
}

function unavailable(found: CarryListed): string {
  return found.changed ? `${nameOf(found.changed)} changed since` : found.reason!;
}

async function undo(found: CarryListed): Promise<void> {
  busy.value = found.id;
  refused.value = "";
  warned.value = [];
  try {
    const done = await undoCarry(props.draft, found.id);
    warned.value = [...done.warnings, ...placementNotes("Undone", done)];
    useConsoleStore().webapp("undo carry", undoneText(done));
    useCarryStore().undone(props.draft, found.id);
    emit("changed");
    await load();
  } catch (error) {
    refused.value = writeProblem(error);
  } finally {
    busy.value = null;
  }
}
</script>

<template>
  <div data-carries-panel class="flex flex-col gap-4 overflow-y-auto text-sm">
    <ul v-if="warned.length" data-undo-warnings role="status" class="text-xs">
      <li v-for="item in warned" :key="item">{{ item }}</li>
    </ul>
    <p v-for="id in unfinished" :key="id" data-carries-unfinished class="text-rejected-foreground text-xs">Unfinished carry, Undo or rollback {{ id }}: the next carry, Undo or rollback on this draft, or the next webapp start, finishes it.</p>
    <p v-if="problem" role="alert">{{ problem }}</p>
    <p v-else-if="!carries" role="status">Loading the carries…</p>
    <p v-else-if="!carries.length" data-carries-empty>No carry has come into this draft. Copy or move a section from another draft with its ⋯ button or the toolbar's Carry….</p>
    <template v-else>
      <Card class="gap-0 overflow-x-auto p-0">
        <table class="w-full text-sm [&_td]:px-3 [&_td]:py-2 [&_th]:px-3 [&_th]:py-2">
          <thead class="bg-muted text-start text-xs">
            <tr>
              <th scope="col" class="text-start">When</th>
              <th scope="col" class="text-start">Kind</th>
              <th scope="col" class="text-start">What</th>
              <th scope="col" class="text-start">Undo</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="found in carries" :key="found.id" data-carry-row :class="['border-t align-top', found.id === chosen && 'bg-kept/40']">
              <td class="whitespace-nowrap tabular-nums">{{ when(found.at) }}</td>
              <td v-if="!found.readable">?</td>
              <td v-if="!found.readable">A carry record Undo cannot read</td>
              <td v-if="found.readable">{{ found.kind === "move" ? "Move" : "Copy" }}</td>
              <td v-if="found.readable">
                <button type="button" class="text-start underline-offset-2 hover:underline" :aria-pressed="found.id === chosen" @click="chosen = found.id">
                  {{ nameOf(found.source) }} {{ found.selection.kind === "section" ? `“${found.selection.value}”` : `lines ${found.selection.start}–${found.selection.end}` }} → {{ placed(found.position) }}
                </button> <span class="text-muted-foreground block text-xs">{{ found.citekeys.length }} {{ found.citekeys.length === 1 ? "citekey" : "citekeys" }} · {{ found.figures.length }} {{ found.figures.length === 1 ? "figure" : "figures" }} · {{ found.glossary.length }} glossary {{ found.glossary.length === 1 ? "term" : "terms" }}</span>
              </td>
              <td>
                <Button v-if="found.undoable" size="sm" variant="outline" data-row-undo :disabled="busy !== null || blocked !== null" :title="blocked ?? undefined" :aria-describedby="blocked ? 'carries-undo-blocked' : undefined" @click="undo(found)">Undo</Button>
                <span v-else data-undo-unavailable class="text-rejected-foreground text-xs">Undo unavailable: {{ unavailable(found) }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </Card>
      <p v-if="blocked" id="carries-undo-blocked" data-undo-blocked class="text-xs">{{ blocked }}</p>
      <p v-if="refused" role="alert" class="text-destructive">{{ refused }}</p>
      <section v-if="selected" data-carry-detail class="flex flex-col gap-2">
        <h3 class="text-muted-foreground text-xs font-semibold tracking-wide uppercase">The selected carry · {{ selected.id }}</h3>
        <div class="grid gap-3 md:grid-cols-2">
          <Card data-carry-files class="gap-1 px-4 py-3">
            <h4 class="font-semibold">Files it wrote</h4>
            <ul>
              <li v-for="path in selected.written" :key="path">
                <span class="break-all">{{ path.replace(/^content\/(drafts|dossiers)\//, "") }}</span>
                <span v-if="path === selected.changed" class="text-rejected-foreground ms-1 whitespace-nowrap">changed since</span>
                <span v-else class="text-kept-foreground ms-1 whitespace-nowrap">✓ unchanged since</span>
              </li>
            </ul>
            <p class="text-muted-foreground">Created: {{ selected.created.map((path) => path.replace(/^content\/(drafts|dossiers)\//, "")).join(", ") || "none" }}</p>
          </Card>
          <Card data-carry-audit class="gap-1 px-4 py-3">
            <h4 class="font-semibold">Audit</h4>
            <template v-if="selected.removed_rejected_rows.length">
              <p>Removed from rejected.md:</p>
              <pre v-for="row in selected.removed_rejected_rows" :key="row" class="font-mono text-xs whitespace-pre-wrap">{{ row }}</pre>
            </template>
            <p>Choices taken: {{ selected.choices.map((choice) => `${choice.flag} ${choice.taken}`).join(", ") || "none met" }}</p>
            <p class="break-all">Snapshots: {{ selected.snapshots.join(", ") }}</p>
          </Card>
        </div>
      </section>
    </template>
  </div>
</template>
