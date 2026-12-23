<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { REWRITE, type RewriteRow } from "./context";

defineProps<{ row: RewriteRow }>();
const rewrite = inject(REWRITE)!;
</script>

<template><Button v-if="!row.accepted" size="xs" variant="outline" @click="rewrite.reject(row.thread)">Reject</Button></template>
