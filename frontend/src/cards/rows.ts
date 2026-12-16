import { computed } from "vue";

import { groupRows, type Placed } from "./groups";
import type { CardsState } from "./state";
import type { Anchor, CardFilter, CardRow, CardType, View } from "./types";

export interface Dot {
  at: number;
  tone: string;
}

export interface RowSource {
  view: View;
  types: CardType[];
  anchor: (row: CardRow, type: CardType) => Anchor;
  revision: number;
}

const VIEWS: Record<View, string> = { edit: "Edit", read: "Read" };

export function useCardRows(props: RowSource, state: CardsState) {
  const available = (type: CardType) => type.views.includes(props.view);
  const on = (type: CardType) => available(type) && !state.off.includes(type.name);
  const chosen = (type: CardType) => type.filters.filter((filter) => state.filter[type.name]?.includes(filter.key));
  const pressed = (type: CardType, filter: CardFilter) => chosen(type).includes(filter) || (!chosen(type).length && filter === type.filters[0]);
  const shownOf = (type: CardType) => {
    const tests = chosen(type).length ? chosen(type) : [type.filters[0]!];
    return type.rows().filter((row) => tests.some((filter) => filter.test(row)));
  };
  const counted = (type: CardType) => shownOf(type).filter((row) => !row.quiet).length;
  const label = (type: CardType) => (available(type) ? `${type.name}${type.none?.() ? " · none" : ` ${counted(type)}`}` : `${type.name} · ${type.views.map((view) => VIEWS[view]).join(" and ")} view only`);
  const any = computed(() => props.types.some((type) => available(type) && (type.rows().length > 0 || Boolean(type.active?.()))));
  const shown = computed(() => props.types.filter(on));
  const count = computed(() => shown.value.reduce((sum, type) => sum + counted(type), 0));
  const changedFilters = computed(() => shown.value.filter((type) => chosen(type).length).length);
  const placed = computed<Placed[]>(() => {
    void props.revision;
    return shown.value.flatMap((type) => shownOf(type).map((row) => ({ key: `${type.name}:${row.id}`, row, type, anchor: props.anchor(row, type) })));
  });
  const groups = computed(() => groupRows(placed.value));
  const dots = computed<Dot[]>(() => (state.hidden ? placed.value.filter((one) => one.row.line > 0).map((one) => ({ at: one.anchor.at, tone: one.type.tone })) : []));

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

  return { available, on, pressed, shownOf, counted, label, any, shown, count, changedFilters, groups, dots, pick, toggleType };
}
