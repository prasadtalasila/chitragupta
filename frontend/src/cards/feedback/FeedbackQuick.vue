<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { FEEDBACK, type FeedbackRow } from "./context";

defineProps<{ row: FeedbackRow }>();
const feedback = inject(FEEDBACK)!;
</script>

<template><Button v-if="!row.comment.accepted" size="xs" variant="outline" @click="feedback.discard(row.id)">Discard</Button></template>
