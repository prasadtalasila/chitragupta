import { defineStore } from "pinia";

export const useShellStore = defineStore("shell", {
  state: () => ({
    corpusDrawerOpen: false,
    menuOpen: false,
    newConversationOpen: false,
    rollbackOpen: false,
    shortcutsOpen: false,
    // The narrow tier's search box, expanded over the top bar.
    searchOpen: false,
    // Said politely outside the panes, so it is heard while the pane that said it is a background tab.
    said: "",
  }),
  getters: {
    anyOpen: (state): boolean =>
      state.corpusDrawerOpen || state.menuOpen || state.newConversationOpen || state.rollbackOpen || state.shortcutsOpen,
  },
});
