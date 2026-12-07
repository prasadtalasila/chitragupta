import { createRouter, createWebHashHistory, type RouteRecordRaw, type Router } from "vue-router";

import { CORPUS_VIEWS } from "@/corpus/views";

// Every screen loads on first visit, to keep it out of the initial JS (the 150 KB budget).
const LandingScreen = () => import("@/screens/LandingScreen.vue");
const CorpusScreen = () => import("@/screens/CorpusScreen.vue");
const ReaderScreen = () => import("@/screens/ReaderScreen.vue");
const DraftWorkspace = () => import("@/screens/DraftWorkspace.vue");
const BookScreen = () => import("@/screens/BookScreen.vue");

const CORPUS: RouteRecordRaw[] = CORPUS_VIEWS.map((view) => ({ path: view.path, name: view.id, component: CorpusScreen, meta: { screen: "corpus", view: view.id } }));

// The old screens' links: their queries are the views' own, so each is kept as it was.
const MOVED: RouteRecordRaw[] = [
  { path: "/corpus", redirect: (to) => ({ path: "/corpus/search", query: to.query }) },
  { path: "/topics", redirect: (to) => ({ path: "/corpus/topics/table", query: to.query }) },
  { path: "/topics/graph", redirect: (to) => ({ path: "/corpus/topics/graph", query: to.query }) },
  { path: "/commands/doctor", redirect: (to) => ({ path: "/corpus/doctor", query: to.query }) },
  { path: "/commands/:leaf(.*)*", redirect: { path: "/", query: {} } },
];

export function createAppRouter(): Router {
  return createRouter({
    history: createWebHashHistory(),
    routes: [
      { path: "/", name: "landing", component: LandingScreen, meta: { screen: "landing" } },
      ...CORPUS,
      ...MOVED,
      // Any text after /paper/ reaches the core, whose citekey check is the one that refuses.
      { path: "/paper/:citekey(.*)", name: "paper", component: ReaderScreen, meta: { screen: "reader" } },
      // The retired workspace: its Corpus and Paper live in a draft's Outline step now.
      { path: "/workspace/:citekey(.*)?", redirect: (to) => (to.params.citekey ? `/paper/${String(to.params.citekey)}` : "/") },
      // The path is the dossier list's `draft_relpath` as given: the page never composes a domain path.
      { path: "/draft/:draft(.*)", name: "draft", component: DraftWorkspace, meta: { screen: "draft" } },
      { path: "/book/:book(.*)", name: "book", component: BookScreen, meta: { screen: "book" } },
      { path: "/:unknown(.*)*", redirect: "/" },
    ],
  });
}
