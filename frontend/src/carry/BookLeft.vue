<script setup lang="ts">
import { useRouter } from "vue-router";

import type { BookLeft } from "@/api/generated/draft/carry";
import { bookStageUrl, STAGE_NAMES } from "@/book/stageUrl";
import { Button } from "@/components/ui/button";

const props = defineProps<{ book: string; left: readonly BookLeft[] }>();
const emit = defineEmits<{ go: [] }>();
const router = useRouter();

async function go(item: BookLeft): Promise<void> {
  emit("go");
  await router.push(bookStageUrl(item.stage, props.book, item.unit));
}
</script>

<template>
  <ul data-book-left class="flex flex-col gap-1">
    <li v-for="item in left" :key="item.text" class="flex flex-wrap items-center gap-2">
      <Button size="sm" variant="outline" class="min-h-11" data-book-stage :data-stage="item.stage" @click="go(item)">Open {{ STAGE_NAMES[item.stage] }} ▸</Button>
      <span>{{ item.text }}</span>
    </li>
  </ul>
</template>
