<script setup lang="ts">
import { Button } from "@/components/ui/button";

import type { Finding } from "./findings";

defineProps<{ findings: readonly Finding[] }>();
const emit = defineEmits<{ go: [line: number] }>();
</script>

<template>
  <ul v-if="findings.length" aria-label="Findings" class="flex max-h-40 flex-col gap-1 overflow-y-auto text-xs">
    <li v-for="(found, index) in findings" :key="index">
      <Button variant="ghost" size="sm" class="h-auto justify-start py-0.5 text-start" @click="emit('go', found.line)">
        Line {{ found.line }} · {{ found.source }}: {{ found.message }}
      </Button>
    </li>
  </ul>
</template>
