import { defineStore } from "pinia";

export const useShellStore = defineStore("shell", {
  state: () => ({
    // The medium tier's sheet holding a screen's third pane: the Corpus, the results list or the details.
    corpusDrawerOpen: false,
    // The Outline step's Corpus list, in a drawer at the medium tier.
    outlineCorpusOpen: false,
    menuOpen: false,
    newConversationOpen: false,
    rollbackOpen: false,
    shortcutsOpen: false,
    // The narrow tier's search box, expanded over the top bar.
    searchOpen: false,
    // Said politely outside the panes, so it is heard while the pane that said it is a background tab.
    said: "",
    // The explorer's last URL, where the Corpus tab returns.
    explorerPath: "/corpus",
    // The explorer query R1 was entered from, the history entry before it; null when it was not the explorer.
    readerFrom: null as Record<string, string> | null,
    // Said once on the landing, as why a draft link went there instead.
    landingNotice: null as string | null,
    // A short note with one way on, such as where a pick was filed; it hides by itself.
    toast: null as { text: string; action: string; to: string } | null,
    // What the last pick of each passage said, by `citekey#index`, drawn on that passage.
    picked: {} as Record<string, string>,
  }),
  getters: {
    anyOpen: (state): boolean =>
      state.corpusDrawerOpen || state.outlineCorpusOpen || state.menuOpen || state.newConversationOpen || state.rollbackOpen || state.shortcutsOpen,
  },
});
