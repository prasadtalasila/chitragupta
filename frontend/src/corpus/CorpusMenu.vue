<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, type RouteLocationRaw, useRoute } from "vue-router";

import { CORPUS_GROUPS, CORPUS_VIEWS, type CorpusGroup, type CorpusView, keptQuery } from "./views";

// `only`: the one group an icon opened, in the medium tier's sheet.
const props = defineProps<{ current: CorpusView; only?: CorpusGroup | null }>();
const emit = defineEmits<{ chosen: [] }>();
const route = useRoute();

const groups = computed(() =>
  CORPUS_GROUPS.filter((group) => !props.only || group.id === props.only).map((group) => ({ ...group, views: CORPUS_VIEWS.filter((view) => view.group === group.id) })),
);

// No `pane`: on the narrow tier a view opens in its own tab.
function linkTo(view: CorpusView): RouteLocationRaw {
  return { path: view.path, query: keptQuery(props.current, view, route.query) };
}
</script>

<template>
  <nav aria-label="Corpus" data-corpus-menu class="flex flex-col gap-3 text-sm">
    <section v-for="group in groups" :key="group.id" :aria-labelledby="`corpus-group-${group.id}`" :data-group="group.id">
      <h3 :id="`corpus-group-${group.id}`" class="text-muted-foreground mb-1 text-xs font-semibold uppercase">{{ group.label }}</h3>
      <ul class="flex flex-col gap-0.5">
        <li v-for="view in group.views" :key="view.id">
          <RouterLink
            :to="linkTo(view)"
            :data-view-id="view.id"
            :aria-current="view.id === current.id ? 'page' : undefined"
            class="hover:bg-accent aria-[current=page]:bg-accent flex min-h-11 w-full items-center rounded-md px-2"
            @click="emit('chosen')"
          >{{ view.label }}</RouterLink>
        </li>
      </ul>
    </section>
  </nav>
</template>
