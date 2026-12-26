import { computed, reactive } from "vue";

import type { CardRow, CardType } from "./types";

// Each draft's rows hidden for now, in this page's memory alone: every view shares them, closing an editor keeps them
// and a reload ends them.
const held = reactive(new Map<string, Set<string>>());

export function forgetHidden(): void {
  held.clear();
}

// By the words a row is about and never its line, so an edit elsewhere keeps it hidden. `nth` tells two rows about
// the same words apart.
function keysOf(type: CardType): { row: CardRow; key: string | null }[] {
  const seen = new Map<string, number>();
  return type.rows().map((row) => {
    if (row.hide === undefined) return { row, key: null };
    const nth = seen.get(row.hide) ?? 0;
    seen.set(row.hide, nth + 1);
    return { row, key: `${type.name}:${row.hide}:${nth}` };
  });
}

export function useHiddenRows(draft: () => string, types: () => readonly CardType[]) {
  const mine = computed(() => held.get(draft()));
  const isHidden = (key: string | null) => key !== null && Boolean(mine.value?.has(key));
  const rowsOf = (type: CardType) => keysOf(type).flatMap(({ row, key }) => (isHidden(key) ? [] : [row]));
  const count = computed(() => (mine.value?.size ? types().reduce((sum, type) => sum + keysOf(type).filter(({ key }) => isHidden(key)).length, 0) : 0));

  function hide(type: CardType, id: string): void {
    const { key } = keysOf(type).find(({ row }) => row.id === id)!;
    held.set(draft(), new Set([...(mine.value ?? []), key!]));
  }

  return { rowsOf, count, hide, showAll: () => void held.delete(draft()) };
}
