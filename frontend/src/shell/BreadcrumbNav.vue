<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, type RouteLocationRaw, useRoute } from "vue-router";

import { CORPUS_GROUPS, CORPUS_VIEWS, corpusView } from "@/corpus/views";
import { parseQuery, toQuery } from "@/explorer/query";
import { genreLabel } from "@/landing/genres";
import { draftOf, draftUrl } from "@/lib/draftUrls";
import { CARDS_PATH } from "@/profiles/views";
import { useLandingStore } from "@/stores/landing";
import { usePaperStore } from "@/stores/paper";
import { useBookStore } from "@/stores/book";
import { useProfileStore } from "@/stores/profile";
import { useStepsStore } from "@/stores/steps";

export interface Crumb {
  label: string;
  to?: RouteLocationRaw;
  // A title or a query, which gives way when the bar is short; a cut of one pixel would cost any other crumb letters.
  long?: true;
}

const props = defineProps<{ trail?: readonly Crumb[] }>();
const route = useRoute();
const paper = usePaperStore();
const steps = useStepsStore();
const books = useBookStore();
const landing = useLandingStore();
const profile = useProfileStore();

const SCREEN_CRUMBS: Readonly<Record<string, readonly Crumb[]>> = {
  landing: [{ label: "Home" }],
};

const CORPUS: Crumb = { label: "Corpus", to: CORPUS_VIEWS[0]!.path };

// A corpus view's: "Home ▸ Corpus ▸ group ▸ view", the group linking to its first view.
function corpusCrumbs(): Crumb[] {
  const view = corpusView(route.meta.view);
  const group = { label: CORPUS_GROUPS.find((found) => found.id === view.group)!.label, to: CORPUS_VIEWS.find((found) => found.group === view.group)!.path };
  return [{ label: "Home", to: "/" }, CORPUS, group, { label: view.label }];
}

// R1's: "Home ▸ Corpus ▸ Find ▸ “query” ▸ title", Find and the query linking to the search URL its query names.
function readerCrumbs(): Crumb[] {
  const citekey = String(route.params.citekey);
  const state = parseQuery(route.query);
  const back = { name: "search", query: toQuery({ ...state, sel: citekey }) };
  const title = paper.entries[citekey]?.payload?.title ?? citekey;
  const query = state.q.trim() ? [{ label: `“${state.q.trim()}”`, to: back, long: true as const }] : [];
  return [{ label: "Home", to: "/" }, CORPUS, { label: "Find", to: back }, ...query, { label: title, long: true }];
}

// The draft's: "Home ▸ genre ▸ title", both as the core read them; the path, or the key, until its steps load.
function draftCrumbs(): Crumb[] {
  const key = String(route.params.key);
  const draft = draftOf(key, landing.dossiers) ?? key;
  const entry = steps.drafts[draft]?.entry;
  if (!entry) return [{ label: "Home", to: "/" }, { label: draft, long: true }];
  return titled(entry, draft);
}

function titled(entry: { genre: string | null; title: string | null }, draft: string, to?: string): Crumb[] {
  const genre = entry.genre ? { path: "/", query: { genre: entry.genre } } : undefined;
  return [{ label: "Home", to: "/" }, { label: genreLabel(entry.genre), to: genre }, { label: entry.title ?? draft, to, long: true }];
}

// A draft's dossier: "Home ▸ genre ▸ title ▸ view", the title linking to the draft.
function viewCrumbs(view: string): Crumb[] {
  const key = String(route.params.key);
  const listed = landing.dossiers.find((found) => found.name === key);
  const draft = listed?.draft ?? key;
  const entry = steps.drafts[draft]?.entry ?? listed ?? { genre: null, title: null };
  return [...titled(entry, draft, draftUrl(key)), { label: view }];
}

// The book's: "Home ▸ title · Book", the title the core read from its outline.
function bookCrumbs(): Crumb[] {
  const book = String(route.params.book);
  return [{ label: "Home", to: "/" }, { label: `${books.books[book]?.pipeline?.title ?? book} · Book`, long: true }];
}

const CARDS: Crumb = { label: "Cards", to: CARDS_PATH };

// Profiles' own: "Readers ▸ Cards ▸ title", the title the core read from the saved card.
function cardCrumbs(): Crumb[] {
  const name = String(route.params.name);
  return [{ label: "Readers" }, CARDS, { label: profile.titleOf(name), long: true }];
}

const BUILT: Readonly<Record<string, () => Crumb[]>> = { paper: readerCrumbs, drafts: draftCrumbs, dossier: () => viewCrumbs("Dossier"), book: bookCrumbs, cards: () => [{ label: "Readers" }, CARDS], card: cardCrumbs };

const built = computed(() => BUILT[String(route.name)]?.() ?? (route.meta.screen === "corpus" ? corpusCrumbs() : null) ?? SCREEN_CRUMBS[String(route.name)] ?? []);

// The place switcher names Home and Corpus, so a screen's trail starts after them.
const crumbs = computed(() => {
  if (props.trail) return props.trail;
  const trail = built.value[0]?.label === "Home" ? built.value.slice(1) : built.value;
  return trail[0] === CORPUS ? trail.slice(1) : trail;
});
</script>

<template>
  <nav v-if="crumbs.length" aria-label="Breadcrumb" class="min-w-0 text-sm">
    <ol class="flex min-w-0 items-center gap-1">
      <li v-for="(crumb, index) in crumbs" :key="index" class="flex items-center gap-1" :class="crumb.long ? 'min-w-0 shrink' : 'shrink-0'">
        <span v-if="index" aria-hidden="true" class="text-muted-foreground">▸</span>
        <RouterLink v-if="crumb.to && index < crumbs.length - 1" :to="crumb.to" :title="crumb.label" class="text-muted-foreground truncate rounded-sm underline-offset-2 hover:underline">{{ crumb.label }}</RouterLink>
        <span v-else-if="index < crumbs.length - 1" :title="crumb.label" class="text-muted-foreground truncate">{{ crumb.label }}</span>
        <span v-else :title="crumb.label" class="truncate font-medium" aria-current="page">{{ crumb.label }}</span>
      </li>
    </ol>
  </nav>
</template>
