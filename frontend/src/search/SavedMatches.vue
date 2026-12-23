<script setup lang="ts">
import { computed } from "vue";

import { dayOf } from "@/lib/day";
import { type Choice, optionId, useQuickStore } from "@/stores/quick";

const emit = defineEmits<{ choose: [choice: Choice] }>();
const quick = useQuickStore();
const saved = computed(() => quick.choices.filter((choice) => choice.kind === "saved"));
const OPTION = "aria-selected:bg-accent flex cursor-default items-baseline gap-2 rounded-sm px-2 py-1.5";
</script>

<template>
  <div>
    <div :id="optionId(0)" role="option" :aria-selected="quick.active === 0" :class="OPTION" @mousedown.prevent="emit('choose', quick.choices[0]!)">
      <span class="min-w-0 flex-1 truncate">Query the papers for <b>{{ quick.choices[0]!.label }}</b></span>
      {{ " " }}<span class="text-muted-foreground in-aria-selected:text-foreground shrink-0 text-xs">Enter ↵</span>
    </div>
    <div v-if="saved.length" role="group" aria-labelledby="quick-saved">
      <div id="quick-saved" class="text-muted-foreground px-2 pt-2 pb-1 text-xs font-semibold">Saved queries</div>
      <div
        v-for="(choice, index) in saved"
        :id="optionId(index + 1)"
        :key="choice.id"
        role="option"
        :aria-selected="quick.active === index + 1"
        :class="OPTION"
        @mousedown.prevent="emit('choose', choice)"
      >
        <span class="min-w-0 flex-1 truncate">{{ choice.label }}</span>
        {{ " " }}<span class="text-muted-foreground in-aria-selected:text-foreground shrink-0 text-xs">{{ dayOf(choice.at) }}</span>
      </div>
    </div>
  </div>
</template>
