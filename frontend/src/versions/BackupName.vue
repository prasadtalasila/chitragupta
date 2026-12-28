<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{ name: string }>();
const parts = computed(() => props.name.split(/(?<=-)|(?=\.tar\.gz$)/));
</script>

<!-- Broken after a hyphen or before the ending: `break-all` split the ending itself. -->
<template><template v-for="(part, index) in parts" :key="index"><wbr v-if="index">{{ part }}</template></template>
