<script setup lang="ts">
import { computed, onMounted } from "vue";
import { RouterLink, type RouteLocationRaw, useRoute } from "vue-router";

import { tokensKey, useTokensStore } from "@/stores/tokens";
import { menuTotal } from "@/tokens/format";

import { CORPUS_GROUPS, CORPUS_VIEWS, type CorpusGroup, type CorpusView, keptQuery } from "./views";

// `only`: the one group an icon opened, in the medium tier's sheet.
const props = defineProps<{ current: CorpusView; only?: CorpusGroup | null }>();
const emit = defineEmits<{ chosen: [] }>();
const route = useRoute();
const tokens = useTokensStore();
const asides = computed<Readonly<Record<string, string | undefined>>>(() => ({ tokens: menuTotal(tokens.answers[tokensKey("draft", "")]?.payload) }));

onMounted(() => {
  if (!tokens.answers[tokensKey("draft", "")]) void tokens.refresh("draft");
});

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
      <ul class="flex flex-wrap gap-1">
        <li v-for="view in group.views" :key="view.id">
          <RouterLink
            :to="linkTo(view)"
            :data-view-id="view.id"
            :aria-current="view.id === current.id ? 'page' : undefined"
            class="not-aria-[current=page]:hover:bg-accent aria-[current=page]:border-primary aria-[current=page]:bg-primary aria-[current=page]:text-primary-foreground inline-flex min-h-8 items-center gap-1.5 rounded-md border px-2.5"
            @click="emit('chosen')"
          >
            <span>{{ view.label }}</span>
            <span v-if="asides[view.id]" data-view-aside class="text-xs tabular-nums opacity-80"><span class="sr-only">, </span>{{ asides[view.id] }}</span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </nav>
</template>
