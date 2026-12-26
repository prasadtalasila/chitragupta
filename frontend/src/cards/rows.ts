import { computed } from "vue";

import { type Group, groupRows, type Placed } from "./groups";
import { useHiddenRows } from "./hidden";
import type { CardsState } from "./state";
import type { Anchor, CardFilter, CardRow, CardType, Status, View } from "./types";

export interface Dot {
  at: number;
  tone: string;
}

export interface RowSource {
  draft: string;
  view: View;
  types: CardType[];
  anchor: (row: CardRow, type: CardType) => Anchor;
  revision: number;
}

const VIEWS: Record<View, string> = { edit: "Edit", read: "Read" };

// A capsule holds at most ten characters: a count of 100 or more is "99+".
export const capped = (count: number) => (count >= 100 ? "99+" : String(count));

export function useCardRows(props: RowSource, state: CardsState) {
  const available = (type: CardType) => type.views.includes(props.view);
  const on = (type: CardType) => available(type) && !state.off.includes(type.name);
  const chosen = (type: CardType) => type.filters.filter((filter) => state.filter[type.name]?.includes(filter.key));
  const hidden = useHiddenRows(() => props.draft, () => props.types.filter(on));
  const pressed = (type: CardType, filter: CardFilter) => chosen(type).includes(filter) || (!chosen(type).length && filter === type.filters[0]);
  const shownOf = (type: CardType) => {
    const tests = chosen(type).length ? chosen(type) : [type.filters[0]!];
    return hidden.rowsOf(type).filter((row) => tests.some((filter) => filter.test(row)));
  };
  const open = (row: CardRow) => !row.quiet && !row.settled;
  const counted = (type: CardType) => shownOf(type).filter(open).length;
  const capsule = (type: CardType, filter: CardFilter) => `${filter.label} ${capped(hidden.rowsOf(type).filter((row) => filter.test(row) && (filter.settled ? !row.quiet : open(row))).length)}`;
  const only = (type: CardType) => `${type.views.map((view) => VIEWS[view]).join(" and ")} view only`;
  // The types this view does not offer, named once for each reason.
  const missing = computed(() => {
    const named = new Map<string, string[]>();
    for (const type of props.types.filter((found) => !available(found))) named.set(only(type), [...(named.get(only(type)) ?? []), type.name]);
    return [...named].map(([why, names]) => `${names.join(", ")}: ${why}`).join(" · ");
  });
  // The filters pressed besides the default, and in an additive type the default when it was taken off.
  const changed = (type: CardType) => {
    const [first, ...rest] = type.filters;
    return rest.filter((filter) => pressed(type, filter)).length + Number(Boolean(type.additive) && !pressed(type, first!));
  };
  const any = computed(() => props.types.some((type) => available(type) && (type.rows().length > 0 || Boolean(type.active?.()))));
  const shown = computed(() => props.types.filter(on));
  const count = computed(() => shown.value.reduce((sum, type) => sum + counted(type), 0));
  const changedFilters = computed(() => shown.value.reduce((sum, type) => sum + changed(type), 0));
  const statuses = computed(() => shown.value.flatMap((type) => [type.status?.()].filter((found): found is Status => Boolean(found)).map((status) => ({ type, status }))));
  const placed = computed<Placed[]>(() => {
    void props.revision;
    return shown.value.flatMap((type) => shownOf(type).map((row) => ({ key: `${type.name}:${row.id}`, row, type, anchor: props.anchor(row, type) })));
  });
  const groups = computed<Group[]>((before) => groupRows(placed.value, before));
  const dots = computed<Dot[]>(() => (state.hidden ? placed.value.filter((one) => one.row.line > 0 && !one.row.settled).map((one) => ({ at: one.anchor.at, tone: one.type.tone })) : []));

  // The default clears the others; in a multi-select type the rest toggle, and none left means the default. In an
  // additive type every filter toggles, the default among them.
  function pick(type: CardType, filter: CardFilter): void {
    const keys = state.filter[type.name] ?? [];
    if (type.additive) {
      const now = keys.length ? keys : [type.filters[0]!.key];
      state.filter[type.name] = now.includes(filter.key) ? now.filter((key) => key !== filter.key) : [...now, filter.key];
    } else if (filter === type.filters[0]) state.filter[type.name] = [];
    else if (!type.multi) state.filter[type.name] = [filter.key];
    else state.filter[type.name] = keys.includes(filter.key) ? keys.filter((key) => key !== filter.key) : [...keys, filter.key];
  }

  function toggleType(type: CardType): void {
    state.off = on(type) ? [...state.off, type.name] : state.off.filter((name) => name !== type.name);
  }

  return { available, on, pressed, shownOf, counted, capsule, only, missing, any, shown, count, changedFilters, statuses, hidden, groups, dots, pick, toggleType };
}

export type CardRows = ReturnType<typeof useCardRows>;
