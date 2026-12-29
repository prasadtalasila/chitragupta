<script setup lang="ts">
import { computed, onMounted } from "vue";

import type { SetupDoctor } from "@/api/generated/api/setup-doctor";

const props = defineProps<{ checks: SetupDoctor["checks"] | null }>();
const emit = defineEmits<{ read: [] }>();

const attention = computed(() => props.checks!.filter((check) => check.tag !== "ok"));
const passed = computed(() => props.checks!.filter((check) => check.tag === "ok"));

onMounted(() => {
  if (!props.checks) emit("read");
});
</script>

<template>
  <p v-if="!checks">Running chitragupta doctor…</p>
  <div v-else class="space-y-3">
    <p v-if="!attention.length">Nothing needs attention.</p>
    <ul v-else aria-label="Needs attention" class="bg-card rounded-lg border px-4">
      <li v-for="(check, index) in attention" :key="index" class="grid grid-cols-[7rem_minmax(0,1fr)] gap-2 border-t py-2 first:border-t-0">
        <span class="font-semibold">[{{ check.tag }}]</span>
        <span class="break-words">{{ check.message }}</span>
      </li>
    </ul>
    <details class="bg-card rounded-lg border px-4">
      <summary class="cursor-pointer py-2 font-semibold">{{ passed.length }} {{ passed.length === 1 ? "check" : "checks" }} passed</summary>
      <p v-for="(check, index) in passed" :key="index" class="border-t py-2 text-sm break-words">{{ check.message }}</p>
    </details>
  </div>
</template>
