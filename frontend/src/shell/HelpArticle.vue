<script setup lang="ts">
import { nextTick, ref, watch } from "vue";

import { getAssetText } from "@/api/client";
import { Button } from "@/components/ui/button";
import { useHelp } from "@/composables/useHelp";

const props = defineProps<{ slug: string; title: string | undefined }>();
const help = useHelp();
const html = ref("");
const problem = ref("");
const article = ref<HTMLElement | null>(null);
// The heading an in-sheet link asked for, shown once its page is in.
let at = "";

function reveal(): void {
  const heading = at ? document.getElementById(`help-${at}`) : null;
  at = "";
  const target = heading ?? article.value;
  target?.setAttribute("tabindex", "-1");
  target?.focus();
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

watch(() => props.slug, load, { immediate: true });

function follow(event: MouseEvent): void {
  const link = (event.target as Element).closest<HTMLAnchorElement>("a[data-help]");
  if (!link) return;
  event.preventDefault();
  at = link.dataset.at ?? "";
  if (link.dataset.help === props.slug) reveal();
  else void help.show(link.dataset.help);
}
</script>

<template>
  <div class="space-y-3">
    <Button variant="outline" size="sm" @click="help.show('')">Contents</Button>
    <p v-if="title === undefined">There is no help page by that name.</p>
    <p v-else-if="problem" role="alert">{{ problem }}</p>
    <!-- The one v-html in the app: a fragment the build converted from the repository's docs and checked. -->
    <article v-else ref="article" class="help-article" :aria-label="title" v-html="html" @click="follow" />
  </div>
</template>
