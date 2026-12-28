<script setup lang="ts">
import { nextTick, ref, watch } from "vue";

import { getAssetText } from "@/api/client";
import { Button } from "@/components/ui/button";
import { useHelp } from "@/composables/useHelp";
import { useTableBoxes } from "@/lib/tableBoxes";

const props = defineProps<{ slug: string; at: string; title: string | undefined; contents: boolean }>();
const help = useHelp();
const html = ref("");
const problem = ref("");
const article = ref<HTMLElement | null>(null);
useTableBoxes(article);
// The heading an in-sheet link asked for, shown once its page is in.
let linked = "";

function reveal(): void {
  const at = linked || props.at;
  linked = "";
  const heading = at ? document.getElementById(`help-${at}`) : null;
  const target = heading ?? article.value;
  target?.setAttribute("tabindex", "-1");
  target?.focus({ preventScroll: true });
  target?.scrollIntoView?.({ block: "start" });
}

async function load(): Promise<void> {
  html.value = "";
  problem.value = "";
  if (props.title === undefined) return;
  const slug = props.slug;
  const loaded = await getAssetText(`help/${slug}.html`).then(
    (text) => ({ text, problem: "" }),
    (error: Error) => ({ text: "", problem: `This help page could not be loaded (${error.message}).` }),
  );
  // A page asked for later may have answered first.
  if (slug !== props.slug) return;
  html.value = loaded.text;
  problem.value = loaded.problem;
  if (loaded.problem) return;
  await nextTick();
  reveal();
}

watch(
  () => [props.slug, props.at],
  ([slug], before) => (slug === before?.[0] ? reveal() : load()),
  { immediate: true },
);

function follow(event: MouseEvent): void {
  const link = (event.target as Element).closest<HTMLAnchorElement>("a[data-help]");
  if (!link) return;
  event.preventDefault();
  linked = link.dataset.at ?? "";
  if (link.dataset.help === props.slug) reveal();
  else void help.show(link.dataset.help);
}
</script>

<template>
  <div class="space-y-3">
    <Button v-if="contents" variant="outline" size="sm" @click="help.show('')">Contents</Button>
    <p v-if="title === undefined">There is no help page by that name.</p>
    <p v-else-if="problem" role="alert">{{ problem }}</p>
    <!-- A fragment the build converted from the repository's docs and checked. -->
    <article v-else ref="article" class="help-article" :aria-label="title" v-html="html" @click="follow" />
  </div>
</template>
