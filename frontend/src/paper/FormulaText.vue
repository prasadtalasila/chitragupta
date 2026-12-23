<script setup lang="ts">
import { computed, onMounted } from "vue";

import { useSearchStore } from "@/stores/search";

import { engine, loadEngine } from "./engine";
import PassageText from "./PassageText.vue";

const props = defineProps<{ text: string; index: number }>();
const search = useSearchStore();
const html = computed(() => engine.value?.(props.text) ?? null);
// A match is marked in the LaTeX: typeset maths holds no text to mark.
const matched = computed(() => search.marksAt("paper", props.index).spans.length > 0);

onMounted(loadEngine);
</script>

<template>
  <div v-if="html !== null && !matched" class="draft-math" v-html="html" />
  <PassageText v-else :text="text" :index="index" />
</template>
