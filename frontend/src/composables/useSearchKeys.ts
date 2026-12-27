import { useRoute } from "vue-router";

import { useHelp } from "@/composables/useHelp";
import { useSearchBar } from "@/composables/useSearchBar";
import { useWayBack } from "@/composables/useWayBack";
import { escapeStep } from "@/keys/escape";
import { inSearchBar, isSearchBox, leaveSearch } from "@/search/focus";
import { isTextEntry } from "@/shell/panes";
import { useMarksStore } from "@/stores/marks";
import { useQuickStore } from "@/stores/quick";
import { useShellStore } from "@/stores/shell";

// Ctrl+K and the Esc chain; each returns whether it took the key.
export function useSearchKeys(): { find(): boolean; escape(): boolean } {
  const shell = useShellStore();
  const marks = useMarksStore();
  const quick = useQuickStore();
  const help = useHelp();
  const route = useRoute();
  const wayBack = useWayBack();
  const bar = useSearchBar();

  function find(): boolean {
    if (shell.menuOpen || shell.newConversationOpen || shell.shortcutsOpen || help.slug.value !== null) return false;
    void bar.show();
    return true;
  }

  function escape(): boolean {
    const active = document.activeElement;
    const inBox = isSearchBox(active);
    const step = escapeStep({
      // Focus inside any dialog, a sheet's form included, leaves Esc to that dialog; the marked words of a paper read in
      // the details popup are nearer than it.
      dialog: shell.anyOpen || help.slug.value !== null || Boolean(active?.closest(marks.active ? '[role="dialog"]:not([data-reading])' : '[role="dialog"]')),
      // Each takes Esc itself, after this.
      popup: (quick.open && quick.choices.length > 0) || document.querySelector("[data-cite-preview], [data-tint-author]") !== null,
      reader: route.name === "paper" && !inSearchBar(active) && (active === document.body || Boolean(active?.closest('[data-pane="paper"], [data-pane="list"]'))),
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
