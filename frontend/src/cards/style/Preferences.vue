<script setup lang="ts">
import { inject, nextTick, ref } from "vue";

import type { PreferenceRow } from "@/api/preferences";
import { BACK_TO_FILTERS } from "@/cards/focus";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import { STYLE } from "./context";

defineOptions({ name: "StylePreferences" });

const { preferences } = inject(STYLE)!;
const toFilters = inject(BACK_TO_FILTERS)!;
// The proposal whose places are listed.
const placed = ref<string | null>(null);
const said = ref<HTMLElement | null>(null);
const list = ref<HTMLElement | null>(null);
const link = ref<HTMLElement | null>(null);
const none = ref<HTMLElement | null>(null);

const many = (count: number, one: string, more: string) => `${count} ${count === 1 ? one : more}`;
const madeOf = ({ kind, count }: PreferenceRow) => (kind === "silence" ? many(count, "dismissal", "dismissals") : many(count, "fix", "fixes"));
const startOf = (sentence: string) => (/[.?!]$/.test(sentence) ? sentence : `${sentence}…`);

// The button pressed may have gone, and the focus with it, to the body or the dialog itself. A person who has moved it
// elsewhere meanwhile keeps it there.
const fell = (pressed: EventTarget | null) => [null, document.body, pressed, document.querySelector("[data-preference-list]")].includes(document.activeElement);

async function answered(event: Event, answer: Promise<boolean>): Promise<void> {
  const pressed = event.currentTarget;
  if (!(await answer)) return;
  await nextTick();
  if (!fell(pressed)) return;
  if (said.value) said.value.focus();
  else toFilters(event);
}

async function remove(event: Event, id: string, at: number): Promise<void> {
  const pressed = event.currentTarget;
  if (!(await preferences.remove(id))) return;
  await nextTick();
  if (!fell(pressed)) return;
  if (!preferences.listing) return toFilters(event);
  const left = list.value?.querySelectorAll<HTMLElement>("button");
  (left?.[Math.min(at, left.length - 1)] ?? none.value!).focus();
}

function closed(event: Event): void {
  event.preventDefault();
  if (link.value) link.value.focus();
  else toFilters(event);
}
</script>

<template>
  <div v-if="preferences.shown" data-preferences class="flex flex-col gap-1.5">
    <p v-if="preferences.problem" role="alert" class="text-destructive">{{ preferences.problem }}</p>
    <section v-else-if="preferences.proposal" aria-label="Suggested preference" class="bg-background border-s-rejected-foreground flex flex-col gap-1.5 rounded-lg border border-s-[3px] p-2 shadow-xs">
      <p class="text-muted-foreground">{{ preferences.proposal.says }}</p>
      <p class="font-semibold">{{ preferences.proposal.asks }}</p>
      <div class="flex flex-wrap items-center gap-1.5">
        <Button size="xs" @click="answered($event, preferences.answer(preferences.proposal.id, true))">Yes</Button>
        <Button size="xs" variant="outline" @click="answered($event, preferences.answer(preferences.proposal.id, false))">Not now</Button>
        <button
          type="button"
          class="ms-auto underline underline-offset-2"
          :aria-expanded="placed === preferences.proposal.id"
          @click="placed = placed === preferences.proposal.id ? null : preferences.proposal.id"
        >
          {{ placed === preferences.proposal.id ? "Hide the places" : `Show the ${preferences.proposal.places.length} places` }}
        </button>
      </div>
      <p v-if="preferences.refused?.id === preferences.proposal.id" role="alert" class="text-destructive">{{ preferences.refused.text }}</p>
      <ul v-if="placed === preferences.proposal.id" tabindex="0" aria-label="The places" class="flex max-h-64 flex-col divide-y overflow-y-auto border-t">
        <li v-for="(place, at) in preferences.proposal.places" :key="at" class="py-1">
          <p class="flex gap-2">
            <span class="truncate font-medium" :title="place.draft">{{ place.draft }}</span><span class="text-muted-foreground ms-auto shrink-0">{{ place.date }}</span>
          </p>
          <p class="truncate" :title="place.sentence">“{{ startOf(place.sentence) }}”</p>
          <p v-if="place.reason" class="text-muted-foreground">{{ place.reason }}</p>
        </li>
      </ul>
    </section>
    <p v-if="preferences.said" ref="said" role="status" tabindex="-1" data-preference-said class="bg-accent rounded px-2 py-1">
      {{ preferences.said.text }}
      <template v-if="preferences.said.undo">· <button type="button" class="underline underline-offset-2" @click="answered($event, preferences.remove(preferences.said.undo))">Undo</button></template>
    </p>
    <p v-if="preferences.said?.undo && preferences.refused?.id === preferences.said.undo" role="alert" class="text-destructive">{{ preferences.refused.text }}</p>
    <p v-if="preferences.hidden || preferences.inForce.length" class="text-muted-foreground flex items-center gap-1">
      <span v-if="preferences.hidden">{{ many(preferences.hidden, "style finding", "style findings") }} not shown</span>
      <button v-if="preferences.inForce.length" ref="link" type="button" data-open-preferences aria-haspopup="dialog" class="ms-auto underline underline-offset-2" @click="preferences.listing = true">
        Preferences ({{ preferences.inForce.length }})
      </button>
    </p>
  </div>
  <Dialog :open="preferences.listing" @update:open="preferences.listing = $event">
    <DialogContent data-preference-list class="sm:max-w-xl" @close-auto-focus="closed">
      <DialogHeader>
        <DialogTitle>Style preferences</DialogTitle>
        <DialogDescription>They apply to every draft in this project. The writing standards still win.</DialogDescription>
      </DialogHeader>
      <ul v-if="preferences.inForce.length" ref="list" class="flex max-h-[60vh] flex-col divide-y overflow-y-auto text-sm">
        <li v-for="(row, at) in preferences.inForce" :key="row.id" data-preference class="flex items-center gap-3 py-2">
          <span class="min-w-0 flex-1">
            <span class="block font-medium">{{ row.says }}</span>
            <span class="text-muted-foreground block text-xs">{{ row.rule.split(".").pop() }} · {{ madeOf(row) }} in {{ many(row.drafts, "draft", "drafts") }} · {{ row.date }}</span>
            <span v-if="preferences.refused?.id === row.id" role="alert" class="text-destructive block text-xs">{{ preferences.refused.text }}</span>
          </span>
          <Button size="xs" variant="outline" :aria-label="`Remove “${row.says}”`" @click="remove($event, row.id, at)">Remove</Button>
        </li>
      </ul>
      <p v-else ref="none" tabindex="-1" class="text-sm">No preference is in force.</p>
      <p v-if="preferences.said && !preferences.said.undo" role="status" class="text-muted-foreground text-xs">{{ preferences.said.text }}</p>
    </DialogContent>
  </Dialog>
</template>
