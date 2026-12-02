import { defineStore } from "pinia";

export const useShellStore = defineStore("shell", {
  state: () => ({ corpusDrawerOpen: false, menuOpen: false, newConversationOpen: false, shortcutsOpen: false }),
  getters: {
    anyOpen: (state): boolean =>
      state.corpusDrawerOpen || state.menuOpen || state.newConversationOpen || state.shortcutsOpen,
  },
});
