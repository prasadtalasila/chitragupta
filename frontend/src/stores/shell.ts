import { defineStore } from "pinia";

export const useShellStore = defineStore("shell", {
  state: () => ({
    // The medium tier's sheet holding a screen's third pane: the results list, the rail or the details.
    corpusDrawerOpen: false,
    menuOpen: false,
    newConversationOpen: false,
    rollbackOpen: false,
    shortcutsOpen: false,
    // The narrow tier's search bar, under the heading of the screen's main pane. Home opens with it.
    searchOpen: false,
    // Said politely outside the panes, so it is heard while the pane that said it is a background tab.
    said: "",
    // The corpus screen's last URL, where the Corpus tab returns.
    explorerPath: "/corpus/search",
    // The view last open in this tab under each Corpus menu entry, by entry id.
    lastView: {} as Record<string, string>,
    // The papers' list R1 was entered from, the history entry before it; null when it was neither Find nor All papers.
    readerFrom: null as { name: string; query: Record<string, string> } | null,
    // R1 was entered from the Query page.
    readerFromQuery: false,
    // Said once on the landing, as why a draft link went there instead.
    landingNotice: null as string | null,
    // A short note with one way on, such as where a pick was filed; it hides by itself.
    toast: null as { text: string; action?: string; to?: string } | null,
    // What the last pick of each passage said, by `citekey#index`, drawn on that passage.
    picked: {} as Record<string, string>,
  }),
  getters: {
    anyOpen: (state): boolean =>
      state.corpusDrawerOpen || state.menuOpen || state.newConversationOpen || state.rollbackOpen || state.shortcutsOpen,
  },
});
