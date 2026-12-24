<script setup lang="ts">
import { Button } from "@/components/ui/button";

import type { SkeletonRow } from "./context";

defineProps<{ row: SkeletonRow }>();
const emit = defineEmits<{ open: [] }>();
</script>

<template>
  <Button size="xs" variant="outline" @click="emit('open')">Settle…</Button>
</template>
