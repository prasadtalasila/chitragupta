import { createRouter, createWebHashHistory, type RouteRecordRaw, type Router, type RouterHistory } from "vue-router";

import { CORPUS_VIEWS, SYNC_PATH } from "@/corpus/views";
import { draftLocation, reportAt } from "@/lib/draftUrls";
import { CARDS_PATH } from "@/profiles/views";

// Every screen loads on first visit, to keep it out of the initial JS (the 170 KB budget).
const LandingScreen = () => import("@/screens/LandingScreen.vue");
const CorpusScreen = () => import("@/screens/CorpusScreen.vue");
const ReaderScreen = () => import("@/screens/ReaderScreen.vue");
const DraftWorkspace = () => import("@/screens/DraftWorkspace.vue");
const BookScreen = () => import("@/screens/BookScreen.vue");
const DossierScreen = () => import("@/screens/DossierScreen.vue");
const ProfilesScreen = () => import("@/screens/ProfilesScreen.vue");
const ActivityScreen = () => import("@/screens/ActivityScreen.vue");

const CORPUS: RouteRecordRaw[] = CORPUS_VIEWS.map((view) => ({ path: view.path, name: view.id, component: CorpusScreen, meta: { screen: "corpus", view: view.id } }));

// The old screens' links: their queries are the views' own, so each is kept as it was.
const MOVED: RouteRecordRaw[] = [
  { path: "/corpus", redirect: (to) => ({ path: "/corpus/search", query: to.query }) },
  { path: "/corpus/enrich", redirect: SYNC_PATH },
  { path: "/topics", redirect: (to) => ({ path: "/corpus/topics/table", query: to.query }) },
  { path: "/topics/graph", redirect: (to) => ({ path: "/corpus/topics/graph", query: to.query }) },
  { path: "/commands/doctor", redirect: (to) => ({ path: "/corpus/doctor", query: to.query }) },
  { path: "/commands/:leaf(.*)*", redirect: { path: "/", query: {} } },
];

// One listener for the window, so it reads the newest router's history: a listener per router would outlive it.
let shown: RouterHistory;

// A same-document fragment ("#gaps", or "#" alone) is never a route: a link a re-render detached navigates the
// page to it without reaching any click handler, as a typed fragment does, so the route it replaced is put back
// before the router reads it. The entry the fragment added stays, as a second copy of the route Back passes over.
function keepRoute(event: PopStateEvent): void {
  if (window.location.hash.startsWith("#/")) return;
  event.stopImmediatePropagation();
  window.history.replaceState(shown.state, "", `#${shown.location}`);
}

export function createAppRouter(): Router {
  // Ahead of the history's own popstate listener, which must never see the fragment.
  window.addEventListener("popstate", keepRoute);
  shown = createWebHashHistory();
  return createRouter({
    history: shown,
    routes: [
      { path: "/", name: "landing", component: LandingScreen, meta: { screen: "landing" } },
      { path: "/activity", name: "activity", component: ActivityScreen, meta: { screen: "activity" } },
      ...CORPUS,
      { path: "/profiles", redirect: CARDS_PATH },
      { path: CARDS_PATH, name: "cards", component: ProfilesScreen, meta: { screen: "profiles" } },
      // Any name reaches the core, whose check is the one that refuses.
      { path: `${CARDS_PATH}/:name`, name: "card", component: ProfilesScreen, meta: { screen: "profiles" } },
      ...MOVED,
      // Any text after /paper/ reaches the core, whose citekey check is the one that refuses.
      { path: "/paper/:citekey(.*)", name: "paper", component: ReaderScreen, meta: { screen: "reader" } },
      // The retired workspace: its Corpus and Paper live in a draft's Outline step now.
      { path: "/workspace/:citekey(.*)?", redirect: (to) => (to.params.citekey ? { name: "paper", params: { citekey: String(to.params.citekey) } } : "/") },
      // The key is the dossier list's `name`; the views after "/-/" are matched first.
      { path: "/drafts/:key(.*)/-/dossier/:file?", name: "dossier", component: DossierScreen, meta: { screen: "dossier" } },
      // The retired review page: its pane and its JSON view went with it.
      { path: "/drafts/:key(.*)/-/reviews/:kind?", redirect: (to) => reportAt(String(to.params.key), String(to.params.kind ?? ""), { ...to.query, pane: undefined, as: undefined }) },
      { path: "/drafts/:key(.*)", name: "drafts", component: DraftWorkspace, meta: { screen: "draft" } },
      // An old link names the draft's path; the dossier list gives its key.
      { path: "/draft/:draft(.*)", component: DraftWorkspace, beforeEnter: (to) => draftLocation(String(to.params.draft), to.query) },
      { path: "/book/:book(.*)", name: "book", component: BookScreen, meta: { screen: "book" } },
      { path: "/:unknown(.*)*", redirect: "/" },
    ],
  });
}
