import { type Ref, ref, watch } from "vue";

import type { Group } from "./groups";

// A row the person opened or closed stays so while it is placed, whichever card it falls into; one they have not
// touched is open alone on its card and closed among others.
export function useOpenRows(groups: Ref<Group[]>) {
  const chosen = ref(new Map<string, boolean>());
  const isOpen = (group: Group, key: string) => chosen.value.get(key) ?? group.rows.length === 1;
  const choose = (key: string, open: boolean) => (chosen.value = new Map(chosen.value).set(key, open));
  const flip = (group: Group, key: string) => choose(key, !isOpen(group, key));
  const fold = (group: Group) => group.rows.forEach((one) => choose(one.key, false));

  watch(groups, (now) => {
    const placed = new Set(now.flatMap((group) => group.rows.map((one) => one.key)));
    if ([...chosen.value.keys()].some((key) => !placed.has(key))) chosen.value = new Map([...chosen.value].filter(([key]) => placed.has(key)));
  });

  return { chosen, isOpen, flip, fold };
}
