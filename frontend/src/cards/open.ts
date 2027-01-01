import { type Ref, ref, watch } from "vue";

import type { Group } from "./groups";

const SETTLED = "settled:";

// A row the person opened or closed stays so while it is placed, whichever card it falls into; one they have not
// touched is open alone on its card and closed among others. A settled row is closed until it is pressed, and what it
// was before stands again once it is settled no more.
export function useOpenRows(groups: Ref<Group[]>) {
  const chosen = ref(new Map<string, boolean>());
  const settled = (group: Group, key: string) => Boolean(group.rows.find((one) => one.key === key)!.row.settled);
  const stateOf = (group: Group, key: string) => (settled(group, key) ? SETTLED + key : key);
  const isOpen = (group: Group, key: string) => chosen.value.get(stateOf(group, key)) ?? (group.rows.length === 1 && !settled(group, key));
  const choose = (key: string, open: boolean) => (chosen.value = new Map(chosen.value).set(key, open));
  // The person opened it, where `isOpen` is also true of a card alone on its line.
  const asked = (group: Group, key: string) => chosen.value.get(stateOf(group, key)) === true;
  const flip = (group: Group, key: string) => choose(stateOf(group, key), !isOpen(group, key));
  const fold = (group: Group) => group.rows.forEach((one) => choose(stateOf(group, one.key), false));

  watch(groups, (now) => {
    const placed = new Set(now.flatMap((group) => group.rows.flatMap((one) => (one.row.settled ? [one.key, SETTLED + one.key] : [one.key]))));
    if ([...chosen.value.keys()].some((key) => !placed.has(key))) chosen.value = new Map([...chosen.value].filter(([key]) => placed.has(key)));
  });

  return { chosen, isOpen, asked, flip, fold };
}
