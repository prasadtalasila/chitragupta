<script setup lang="ts">
import { onMounted, reactive } from "vue";

import { Button } from "@/components/ui/button";
import { useLandingStore } from "@/stores/landing";

import type { ActivityAsk } from "./ask";

const props = defineProps<{ ask: ActivityAsk }>();
const emit = defineEmits<{ ask: [ActivityAsk] }>();
const landing = useLandingStore();
const form = reactive({ since: props.ask.since ?? "", draft: props.ask.draft ?? "", stale: props.ask.stale, limit: props.ask.limit });
const FIELD = "border-input bg-background rounded-md border px-2 py-1 text-sm";

function show(): void {
  emit("ask", { since: form.since || undefined, draft: form.draft.trim() || undefined, stale: form.stale, limit: form.limit > 0 ? form.limit : props.ask.limit });
}

onMounted(() => void landing.ensure());
</script>

<template>
  <form data-activity-filters class="flex flex-wrap items-end gap-3" @submit.prevent="show">
    <label class="flex flex-col gap-1 text-xs">
      <span class="text-muted-foreground">Changed since</span>
      <input v-model="form.since" name="since" type="date" :class="FIELD" />
    </label>
    <label class="flex flex-col gap-1 text-xs">
      <span class="text-muted-foreground">Draft</span>
      <input v-model="form.draft" name="draft" type="text" list="activity-drafts" placeholder="any" :class="FIELD" />
      <datalist id="activity-drafts">
        <option v-for="entry in landing.drafts" :key="entry.name" :value="entry.name" />
      </datalist>
    </label>
    <label class="flex items-center gap-2 py-1 text-sm">
      <input v-model="form.stale" name="stale" type="checkbox" />
      Only drafts with stale reviews
    </label>
    <label class="flex flex-col gap-1 text-xs">
      <span class="text-muted-foreground">Limit</span>
      <input v-model.number="form.limit" name="limit" type="number" min="1" :class="[FIELD, 'w-20']" />
    </label>
    <Button type="submit" size="sm">Show</Button>
  </form>
</template>
