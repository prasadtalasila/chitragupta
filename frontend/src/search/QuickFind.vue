<script setup lang="ts">
import { computed } from "vue";

import { useLayoutStore } from "@/stores/layout";
import { type Choice, GROUP_TITLES, optionId, useQuickStore } from "@/stores/quick";

import SavedMatches from "./SavedMatches.vue";

const emit = defineEmits<{ choose: [choice: Choice] }>();
const layout = useLayoutStore();
const quick = useQuickStore();

// Each group's first option's place among all of them, for one active option across every group.
const shown = computed(() => {
  let at = 0;
  return quick.groups
    .filter(([, listed]) => listed.length)
    .map(([group, listed]) => {
      const first = at;
      at += listed.length;
      return { group, listed, first, count: quick.found!.counts[group] };
    });
});
</script>

<template>
  <div
    v-if="quick.open && quick.choices.length"
    id="quick-find"
    role="listbox"
    aria-label="Matches"
    :class="layout.tier === 'narrow' ? 'max-h-[50dvh] [&_[role=option]]:py-3' : 'max-h-[70dvh]'"
    class="bg-background absolute top-full left-0 z-50 mt-1 w-full min-w-72 overflow-y-auto rounded-md border p-1 text-sm shadow-md"
  >
    <SavedMatches v-if="quick.mode === 'query'" @choose="emit('choose', $event)" />
    <template v-else>
    <div v-for="{ group, listed, first, count } in shown" :key="group" role="group" :aria-labelledby="`quick-${group}`">
      <div :id="`quick-${group}`" class="text-muted-foreground px-2 pt-2 pb-1 text-xs font-semibold">{{ GROUP_TITLES[group] }} {{ count }}</div>
      <div
        v-for="(choice, index) in listed"
        :id="optionId(first + index)"
        :key="index"
        role="option"
        :aria-selected="quick.active === first + index"
        class="aria-selected:bg-accent cursor-default truncate rounded-sm px-2 py-1.5"
        @mousedown.prevent="emit('choose', choice)"
      >{{ choice.label }}</div>
    </div>
    <div
      :id="optionId(quick.choices.length - 1)"
      role="option"
      :aria-selected="quick.active === quick.choices.length - 1"
      class="aria-selected:bg-accent mt-1 cursor-default rounded-sm border-t px-2 py-1.5"
      @mousedown.prevent="emit('choose', quick.choices.at(-1)!)"
    >{{ quick.choices.at(-1)!.label }}</div>
    </template>
  </div>
</template>
