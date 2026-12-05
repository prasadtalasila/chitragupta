import { createRouter, createWebHashHistory, type Router } from "vue-router";

// Every screen loads on first visit, to keep it out of the initial JS (the 150 KB budget).
const LandingScreen = () => import("@/screens/LandingScreen.vue");
const ExplorerScreen = () => import("@/screens/ExplorerScreen.vue");
const ReaderScreen = () => import("@/screens/ReaderScreen.vue");
const DraftStepsScreen = () => import("@/screens/DraftStepsScreen.vue");
const BookScreen = () => import("@/screens/BookScreen.vue");
const CommandsScreen = () => import("@/screens/CommandsScreen.vue");
const TopicsScreen = () => import("@/screens/TopicsScreen.vue");

export function createAppRouter(): Router {
  return createRouter({
    history: createWebHashHistory(),
    routes: [
      { path: "/", name: "landing", component: LandingScreen, meta: { screen: "landing" } },
      { path: "/corpus", name: "explorer", component: ExplorerScreen, meta: { screen: "explorer" } },
      // Any text after /paper/ reaches the core, whose citekey check is the one that refuses.
      { path: "/paper/:citekey(.*)", name: "paper", component: ReaderScreen, meta: { screen: "reader" } },
      // The retired workspace: its Corpus and Paper live in a draft's Outline step now.
      { path: "/workspace/:citekey(.*)?", redirect: (to) => (to.params.citekey ? `/paper/${String(to.params.citekey)}` : "/") },
      // The path is the dossier list's `draft_relpath` as given: the page never composes a domain path.
      { path: "/draft/:draft(.*)", name: "draft", component: DraftStepsScreen, meta: { screen: "draft" } },
      { path: "/book/:book(.*)", name: "book", component: BookScreen, meta: { screen: "book" } },
      // The leaf's words joined by "/", as `review/coverage`; one no view names draws the list alone.
      { path: "/commands/:leaf(.*)?", name: "commands", component: CommandsScreen, meta: { screen: "commands" } },
      // One screen, two views of the same store: the switch changes the route, never the state.
      { path: "/topics", name: "topics", component: TopicsScreen, meta: { screen: "topics", view: "table" } },
      { path: "/topics/graph", name: "topics-graph", component: TopicsScreen, meta: { screen: "topics", view: "graph" } },
      { path: "/:unknown(.*)*", redirect: "/" },
    ],
  });
}
