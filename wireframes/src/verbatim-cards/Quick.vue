<script setup lang="ts">
import { Button } from "@/components/ui/button";
defineProps<{ row: any }>();
</script>
<template><Button size="xs" variant="outline">{{ row.state === "accepted" ? "Unaccept" : row.quote ? "Quote it" : "See source" }}</Button></template>
