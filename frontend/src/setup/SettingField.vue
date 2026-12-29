<script setup lang="ts">
import { computed } from "vue";

import type { SetupState } from "@/api/generated/api/setup";

const props = defineProps<{ row: SetupState["settings"][number]; value: string; error: string | undefined; label: string }>();
const emit = defineEmits<{ update: [value: string] }>();

const options = computed(() => {
  if (props.row.kind === "bool") return ["true", "false"];
  if (!props.row.choices.length) return null;
  // A model id the list does not name stays selectable, so a save never replaces it.
  return props.row.choices.includes(props.row.value) ? props.row.choices : [...props.row.choices, props.row.value];
});
const read = (event: Event) => emit("update", (event.target as HTMLInputElement | HTMLSelectElement).value);
</script>

<template>
  <div class="grid gap-1 border-t py-3 first-of-type:border-t-0 sm:grid-cols-[14rem_minmax(0,1fr)] sm:gap-4">
    <label :for="row.name" class="font-mono text-sm break-all">{{ label }}</label>
    <div class="space-y-1">
      <select v-if="options" :id="row.name" :value="value" class="bg-background w-full rounded-md border px-2 py-1.5" @change="read">
        <option v-for="option in options" :key="option" :value="option">{{ option }}</option>
      </select>
      <input v-else :id="row.name" :value="value" class="bg-background w-full rounded-md border px-2 py-1.5" @input="read" />
      <p class="text-muted-foreground text-xs">{{ row.help }}. Default: {{ row.default || "unset" }}</p>
      <p v-if="row.override" class="text-xs">{{ row.override }} is set in the environment and overrides this.</p>
      <p v-if="error" class="text-destructive text-xs">{{ error }}</p>
    </div>
  </div>
</template>
