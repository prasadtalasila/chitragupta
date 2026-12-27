<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

defineProps<{ words: string }>();

// A live region is read out for what changes in it once it is there, so it starts empty.
const heard = ref(false);
let timer: ReturnType<typeof setTimeout>;
onMounted(() => (timer = setTimeout(() => (heard.value = true), 100)));
onBeforeUnmount(() => clearTimeout(timer));
</script>

<template>
  <span role="status" class="sr-only">{{ heard ? words : "" }}</span>
</template>
