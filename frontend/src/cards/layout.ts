import { useEventListener } from "@vueuse/core";
import { onBeforeUnmount, type Ref, ref, watch } from "vue";

import type { Group } from "./groups";

const GAP = 8;

// Each card level with its words, pushed down below the card above when they would overlap, and moved with the
// text's scroll. Only on a wide panel that is shown with cards; `list` holds one `[data-group-key]` element per group.
// `offset`: how far below the text's top the cards start, under the column's header.
export function useCardLayout(groups: Ref<Group[]>, list: Ref<HTMLElement | null>, active: () => boolean, scroller: () => HTMLElement | null, offset: () => number) {
  const tops = ref<Record<string, number>>({});
  const scrollTop = ref(0);
  const observed = new Set<HTMLElement>();
  // A card grows when a row opens or its detail changes; the cards below it move down.
  const resized = window.ResizeObserver ? new ResizeObserver(() => layout()) : null;

  function track(now: HTMLElement[]): void {
    for (const element of [...observed].filter((each) => !now.includes(each))) {
      resized?.unobserve(element);
      observed.delete(element);
    }
    for (const element of now.filter((each) => !observed.has(each))) {
      resized?.observe(element);
      observed.add(element);
    }
  }

  function layout(): void {
    if (!active() || !list.value) return track([]);
    const cards = new Map([...list.value.querySelectorAll<HTMLElement>("[data-group-key]")].map((element) => [element.dataset.groupKey!, element]));
    track([...cards.values()]);
    let floor = 0;
    const next: Record<string, number> = {};
    for (const group of groups.value) {
      const top = Math.max(group.top - offset(), floor);
      next[group.key] = top;
      floor = top + cards.get(group.key)!.offsetHeight + GAP;
    }
    tops.value = next;
  }
  watch([groups, active, offset], layout, { flush: "post" });
  onBeforeUnmount(() => resized?.disconnect());
  useEventListener(scroller, "scroll", () => (scrollTop.value = scroller()!.scrollTop));

  return { tops, scrollTop, layout };
}
