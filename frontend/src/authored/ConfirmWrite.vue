<script setup lang="ts">
import { useResizeObserver } from "@vueuse/core";
import { computed, ref } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useConfirmStore } from "@/stores/confirm";

import WhyOff from "./WhyOff.vue";

const store = useConfirmStore();
const field = computed(() => store.pending?.field);
const flag = computed(() => store.pending?.flag);
// Read only inside the choices, which are drawn only for a confirmation that chooses.
const chosen = computed(() => store.body[store.pending!.choose!] as string[]);

// A list that scrolls is a tab stop, so the keyboard can scroll it; a short one is not.
const list = ref<HTMLElement | null>(null);
const scrolls = ref(false);
useResizeObserver(list, ([entry]) => (scrolls.value = entry!.target.scrollHeight > entry!.target.clientHeight));

function focusCancel(event: Event): void {
  event.preventDefault();
  document.querySelector<HTMLElement>("[data-confirm-cancel]")!.focus();
}
</script>

<!-- The title and the words are the server's, for exactly the values shown; focus starts on Cancel, and only the
primary button, named for the write, posts anything. -->
<template>
  <!-- Nothing here opens it: the only change it reports is a close. -->
  <Dialog :open="store.pending !== null" @update:open="store.cancel()">
    <DialogContent data-confirm-write @open-auto-focus="focusCancel">
      <DialogHeader>
        <DialogTitle>{{ store.last?.title ?? store.pending?.action }}</DialogTitle>
        <DialogDescription>
          <span v-if="store.confirmation" id="confirm-text">{{ store.confirmation.text }}</span>
          <template v-else-if="store.asking">Checking what this writes…</template>
          <template v-else-if="store.missing">Give the {{ field!.label.toLowerCase() }} first.</template>
          <template v-else-if="!store.problem">Checking what this writes…</template>
        </DialogDescription>
      </DialogHeader>
      <!-- The last answer's, so that typing on does not have the same reason read out again. -->
      <WhyOff :words="store.last?.blocked ? store.last.text : ''" />
      <label v-if="field" class="flex flex-col gap-1 text-sm">
        {{ field.label }}
        <textarea
          v-if="field.multiline"
          :value="String(store.body[field.name] ?? '')"
          :name="field.name"
          rows="6"
          class="border-input rounded-md border px-2 py-1"
          @input="store.type(($event.target as HTMLTextAreaElement).value)"
        />
        <input
          v-else
          :value="store.body[field.name] ?? ''"
          :name="field.name"
          class="border-input rounded-md border px-2 py-1"
          @input="store.type(($event.target as HTMLInputElement).value)"
          @keydown.enter.prevent="store.go()"
        />
      </label>
      <div v-if="field?.suggest" role="group" :aria-label="`Suggested for ${field.label}`" class="flex flex-wrap gap-2">
        <Button v-for="value in field.suggest" :key="value" size="sm" variant="outline" data-suggest @click="store.type(value)">{{ value }}</Button>
      </div>
      <label v-if="flag" class="flex min-h-11 items-center gap-2 text-sm">
        <!-- The label is the touch target, so the narrow tier's 44px inputs do not apply to the box. -->
        <input type="checkbox" class="size-4 min-h-4! min-w-4! shrink-0" :name="flag.name" :checked="flag.name in store.body" @change="store.mark(($event.target as HTMLInputElement).checked)" />
        {{ flag.label }}
      </label>
      <!-- A restore may name hundreds of files: they scroll, so the buttons stay on the screen. -->
      <ul v-if="store.confirmation?.details.length" ref="list" aria-label="What this writes" :tabindex="scrolls ? 0 : undefined" class="flex max-h-[45dvh] list-disc flex-col gap-1 overflow-y-auto ps-5 text-sm wrap-anywhere">
        <li v-for="detail in store.confirmation.details" :key="detail">{{ detail }}</li>
      </ul>
      <fieldset v-if="store.pending?.choose && store.confirmation?.choices" class="flex flex-col gap-1 text-sm">
        <legend class="font-semibold">Sources</legend>
        <p v-if="!store.confirmation.choices.length">The draft cites no source.</p>
        <label v-for="choice in store.confirmation.choices" :key="choice" class="flex items-center gap-2">
          <input type="checkbox" :value="choice" :checked="chosen.includes(choice)" @change="store.toggle(choice)" />
          <code>{{ choice }}</code>
        </label>
      </fieldset>
      <p v-if="store.problem" role="alert" class="text-destructive text-sm">{{ store.problem }}</p>
      <DialogFooter>
        <DialogClose as-child>
          <Button variant="outline" data-confirm-cancel>Cancel</Button>
        </DialogClose>
        <Button data-confirm-go :disabled="!store.confirmation || store.confirmation.blocked || store.asking" :aria-describedby="store.confirmation?.blocked ? 'confirm-text' : undefined" @click="store.go()">{{ store.last?.action ?? store.pending?.action }}</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
