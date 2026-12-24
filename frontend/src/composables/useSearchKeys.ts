import { useRoute } from "vue-router";

import { useHelp } from "@/composables/useHelp";
import { useWayBack } from "@/composables/useWayBack";
import { escapeStep } from "@/keys/escape";
import { focusSearchBox, isSearchBox, leaveSearch } from "@/search/focus";
import { isTextEntry } from "@/shell/panes";
import { useLayoutStore } from "@/stores/layout";
import { useMarksStore } from "@/stores/marks";
import { useQuickStore } from "@/stores/quick";
import { useShellStore } from "@/stores/shell";

// Ctrl+K and the Esc chain; each returns whether it took the key.
export function useSearchKeys(): { find(): boolean; escape(): boolean } {
  const layout = useLayoutStore();
  const shell = useShellStore();
  const marks = useMarksStore();
  const quick = useQuickStore();
  const help = useHelp();
  const route = useRoute();
  const wayBack = useWayBack();

  async function reach(): Promise<void> {
    if (layout.tier === "narrow") shell.searchOpen = true;
    // The drawer is modal: focus cannot leave it while it is open.
    shell.corpusDrawerOpen = false;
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
    const inBox = isSearchBox(active);
    const step = escapeStep({
      // Focus inside any dialog, a sheet's form included, leaves Esc to that dialog.
      dialog: shell.anyOpen || help.slug.value !== null || Boolean(active?.closest('[role="dialog"]')),
      // A citekey's preview takes Esc itself, after this.
      popup: (quick.open && quick.choices.length > 0) || document.querySelector("[data-cite-preview]") !== null,
      reader: route.name === "paper" && (active === document.body || Boolean(active?.closest('[data-pane="paper"], [data-pane="list"]'))),
      inSearch: inBox,
      inTextBox: isTextEntry(active),
      searching: inBox ? quick.text !== "" : marks.active,
    });
    if (step === "popup") quick.close();
    else if (step === "clear") (inBox ? quick : marks).clear();
    else if (step === "leave-search") leaveSearch();
    else if (step === "leave") (active as HTMLElement).closest<HTMLElement>("[data-pane]")?.focus();
    else if (step === "back") void wayBack();
    return step !== "dialog" && step !== "none";
  }

  return { find, escape };
}
