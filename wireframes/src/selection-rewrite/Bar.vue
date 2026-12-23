<script setup lang="ts">
import { bus } from "./bus"; import Actions from "./Actions.vue";
</script>
<template><span v-if="bus.mode === 'bar' && bus.sel" class="inline-flex flex-wrap items-center gap-2 border-s ps-2"><span class="text-muted-foreground text-xs">{{ bus.sel.words }} words selected</span><Actions /></span></template>
