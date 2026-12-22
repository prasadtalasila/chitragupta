<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { bus, discard } from "./bus";
defineProps<{ row: any }>();
</script>
<template><Button v-if="!bus.accepted.includes(row.id)" size="xs" variant="outline" @click="discard(row.id)">Discard</Button></template>
