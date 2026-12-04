import { useRoute } from "vue-router";

import { useHelp } from "@/composables/useHelp";
import { useWayBack } from "@/composables/useWayBack";
import { escapeStep } from "@/keys/escape";
import { focusSearchBox, isSearchBox, leaveSearch } from "@/search/focus";
import { isTextEntry } from "@/shell/panes";
import { useLayoutStore } from "@/stores/layout";
import { useQuickStore } from "@/stores/quick";
import { useSearchStore } from "@/stores/search";
import { useShellStore } from "@/stores/shell";

// Ctrl+K and the Esc chain; each returns whether it took the key.
export function useSearchKeys(): { find(): boolean; escape(): boolean } {
  const layout = useLayoutStore();
  const shell = useShellStore();
  const search = useSearchStore();
  const quick = useQuickStore();
  const help = useHelp();
  const route = useRoute();
  const wayBack = useWayBack();

  async function reach(): Promise<void> {
    if (layout.tier === "narrow") shell.searchOpen = true;
    // The drawer is modal: focus cannot leave it while it is open.
    shell.$patch({ corpusDrawerOpen: false, outlineCorpusOpen: false });
    await new Promise((done) => requestAnimationFrame(done));
    focusSearchBox();
  }

  function find(): boolean {
    if (shell.menuOpen || shell.newConversationOpen || shell.shortcutsOpen || help.slug.value !== null) return false;
    void reach();
    return true;
  }

  function escape(): boolean {
    const active = document.activeElement;
    const step = escapeStep({
      // Focus inside any dialog, a sheet's form included, leaves Esc to that dialog.
      dialog: shell.anyOpen || help.slug.value !== null || Boolean(active?.closest('[role="dialog"]')),
      popup: quick.open && quick.choices.length > 0,
      reader: route.name === "paper" && (active === document.body || Boolean(active?.closest('[data-pane="paper"], [data-pane="list"]'))),
      inSearch: isSearchBox(active),
      inTextBox: isTextEntry(active),
      searching: search.active,
    });
    if (step === "popup") quick.close();
    else if (step === "clear") search.clear();
    else if (step === "leave-search") leaveSearch(search.stepPane);
    else if (step === "leave") (active as HTMLElement).closest<HTMLElement>("[data-pane]")?.focus();
    else if (step === "back") void wayBack();
    return step !== "dialog" && step !== "none";
  }

  return { find, escape };
}
