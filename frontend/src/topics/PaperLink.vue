<script setup lang="ts">
import { useRouter } from "vue-router";

import { usePopupPaper } from "@/panes/usePopupPaper";
import { paperLink } from "@/usage/links";

const props = defineProps<{ citekey: string; title?: string }>();
const router = useRouter();
const { read } = usePopupPaper();

// With a key held the browser follows the link to the paper's own page.
function followed(event: MouseEvent): void {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  void read(props.citekey);
}
</script>

<template>
  <a :href="router.resolve(paperLink(citekey)).href" :class="['underline underline-offset-4', !title && 'font-mono']" @click="followed">{{ title ?? citekey }}</a>
  <span v-if="title" class="text-muted-foreground block font-mono text-xs break-all">{{ citekey }}</span>
</template>
