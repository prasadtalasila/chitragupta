import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { findGrouped } from "@/api/explorer";
import type { LedgerFound, LedgerPayload } from "@/api/generated/corpus/ledger";
import { isSearchBox } from "@/search/focus";
import { type Outcome, schedule } from "@/search/schedule";

export type Choice =
  | { kind: "citekey" | "title"; citekey: string; label: string }
  | { kind: "author"; name: string; label: string };

export type Group = "citekeys" | "authors" | "titles";

export function optionId(index: number): string {
  return `quick-option-${index}`;
}

export const GROUP_TITLES: Readonly<Record<Group, string>> = { citekeys: "Citekeys", authors: "Authors", titles: "Titles" };

// Quick-find's grouped matches, on a lane of its own so it never waits behind a search of the passages.
export const useQuickStore = defineStore("quick", () => {
  const text = ref("");
  const found = ref<LedgerFound | null>(null);
  const open = ref(false);
  const active = ref<number | null>(null);

  const groups = computed<[Group, Choice[]][]>(() => {
    if (found.value === null) return [];
    const shown = found.value;
    return [
      ["citekeys", shown.citekeys.map((row): Choice => ({ kind: "citekey", citekey: row.citekey, label: row.citekey }))],
      ["authors", shown.authors.map((author): Choice => ({ kind: "author", name: author.name, label: `${author.name} (${author.papers})` }))],
      ["titles", shown.titles.map((row): Choice => ({ kind: "title", citekey: row.citekey, label: row.title ?? row.citekey }))],
    ];
  });
  const choices = computed(() => groups.value.flatMap(([, listed]) => listed));

  function deliver(_text: string, outcome: Outcome<LedgerPayload>): void {
    if (!outcome.ok || outcome.value.view !== "found") {
      found.value = null;
      open.value = false;
      return;
    }
    found.value = outcome.value;
    active.value = null;
    // A late answer must not reopen the popup once focus has left the box: it would take the next Esc.
    open.value = isSearchBox(document.activeElement);
  }

  const lane = schedule((asked) => findGrouped(asked), deliver, () => text.value.trim());

  function type(value: string): void {
    text.value = value;
    if (value.trim() === "") return close();
    lane.type(value.trim());
  }

  function close(): void {
    open.value = false;
    active.value = null;
  }

  function clear(): void {
    lane.cancel();
    text.value = "";
    found.value = null;
    close();
  }

  // Across every group, stopping at either end.
  function move(by: 1 | -1): void {
    if (!choices.value.length) return;
    open.value = true;
    const last = choices.value.length - 1;
    active.value = active.value === null ? (by === 1 ? 0 : last) : Math.min(last, Math.max(0, active.value + by));
  }

  return { text, found, open, active, groups, choices, type, close, clear, move };
});

