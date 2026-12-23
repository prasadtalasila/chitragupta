<script setup lang="ts">
import { bus } from "./bus";
</script>
<template><p v-if="bus.threads.length" class="text-muted-foreground">Rewrites are not saved; a reload clears them.</p></template>
