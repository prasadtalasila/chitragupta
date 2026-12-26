<script setup lang="ts">
import { computed, onMounted } from "vue";
import { RouterLink, type RouteLocationRaw, useRoute } from "vue-router";

import { useShellStore } from "@/stores/shell";
import { tokensKey, useTokensStore } from "@/stores/tokens";
import { menuTotal } from "@/tokens/format";

import { CORPUS_GROUPS, type CorpusGroup, type CorpusView, MENU, type MenuEntry, corpusView, entryOf, keptQuery } from "./views";

// `only`: the one group an icon opened, in the medium tier's sheet.
const props = defineProps<{ current: CorpusView; only?: CorpusGroup | null }>();
const emit = defineEmits<{ chosen: [] }>();
const route = useRoute();
const tokens = useTokensStore();
const shell = useShellStore();
const asides = computed<Readonly<Record<string, string | undefined>>>(() => ({ tokens: menuTotal(tokens.answers[tokensKey("draft", "")]?.payload) }));

onMounted(() => {
  if (!tokens.answers[tokensKey("draft", "")]) void tokens.refresh("draft");
});

const groups = computed(() =>
  CORPUS_GROUPS.filter((group) => !props.only || group.id === props.only).map((group) => ({ ...group, entries: MENU.filter((entry) => entry.group === group.id) })),
);

// No `pane`: on the narrow tier a view opens in its own tab.
function linkTo(entry: MenuEntry): RouteLocationRaw {
  const view = corpusView(shell.lastView[entry.id] ?? entry.views[0]);
  return { path: view.path, query: keptQuery(props.current, view, route.query) };
}

const here = computed(() => entryOf(props.current).id);
</script>

<template>
  <nav aria-label="Corpus" data-corpus-menu class="flex flex-col gap-3 text-sm">
    <section v-for="group in groups" :key="group.id" :aria-labelledby="`corpus-group-${group.id}`" :data-group="group.id">
      <h3 :id="`corpus-group-${group.id}`" class="text-muted-foreground mb-1 text-xs font-semibold uppercase">{{ group.label }}</h3>
      <ul class="flex flex-col gap-0.5">
        <li v-for="entry in group.entries" :key="entry.id">
          <RouterLink
            :to="linkTo(entry)"
            :data-view-id="entry.id"
            :aria-current="entry.id === here ? 'page' : undefined"
            :aria-describedby="entry.hint ? `corpus-hint-${entry.id}` : undefined"
            class="not-aria-[current=page]:hover:bg-accent aria-[current=page]:border-primary aria-[current=page]:bg-primary aria-[current=page]:text-primary-foreground flex min-h-8 flex-col justify-center rounded-md border px-2.5 py-0.5"
            @click="emit('chosen')"
          >
            <span class="inline-flex items-center gap-1.5">
              <span data-view-label>{{ entry.label }}</span>
              <span v-if="asides[entry.id]" data-view-aside class="text-xs tabular-nums opacity-80"><span class="sr-only">, </span>{{ asides[entry.id] }}</span>
            </span>
            <span v-if="entry.hint" :id="`corpus-hint-${entry.id}`" aria-hidden="true" data-view-hint class="text-xs opacity-80">{{ entry.hint }}</span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </nav>
</template>
