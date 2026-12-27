<script setup lang="ts">
import { computed, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { buttonVariants } from "@/components/ui/button";
import { useRovingBar } from "@/composables/useRovingBar";
import { cn } from "@/lib/utils";

import { type CorpusView, entryOf, keptQuery, viewsOf } from "./views";

const props = defineProps<{ current: CorpusView }>();
const route = useRoute();
const bar = ref<HTMLElement | null>(null);
const views = computed(() => viewsOf(entryOf(props.current)));
const { onKeydown, onFocusin } = useRovingBar(bar, "a", (links) => links.findIndex((link) => link.getAttribute("aria-current") === "page"));
</script>

<template>
  <nav v-if="views.length > 1" ref="bar" aria-label="View" data-view-bar class="mb-2 flex shrink-0" @keydown="onKeydown" @focusin="onFocusin">
    <RouterLink
      v-for="(view, index) in views"
      :key="view.id"
      :to="{ path: view.path, query: keptQuery(current, view, route.query) }"
      :data-view-id="view.id"
      :aria-current="view.id === current.id ? 'page' : undefined"
      :class="cn(buttonVariants({ variant: view.id === current.id ? 'default' : 'outline' }), 'min-h-11 focus-visible:z-10', index > 0 && 'rounded-s-none border-s-0', index < views.length - 1 && 'rounded-e-none')"
    >
      {{ view.label }}
    </RouterLink>
  </nav>
</template>
