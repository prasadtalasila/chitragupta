import { useResizeObserver } from "@vueuse/core";
import { computed, type ComputedRef, nextTick, onMounted, type Ref, ref, watch } from "vue";

import { fitting } from "./fit";

const GAP = 4;
const VIEW_MARGIN = 8;
const MORE = 44;

interface OneRow<T> {
  row: ComputedRef<T[]>;
  inMenu: ComputedRef<T[]>;
  // Every tool is in the row to be measured: a menu taken down now would drop its focus.
  measuring: Ref<boolean>;
}

// Splits a toolbar's tools into those its one row has room for, from the left, and those left for its menu. `bar`
// holds a role=group first and each of `items` carries its tool's data-tool-id. `keyOf`: a tool whose words change is
// as wide as its new words, so its width is kept under them. `lost`: what held the focus, a tool or the menu, is gone from the row.
export function useOneRow<T extends { id: string }>(
  tools: ComputedRef<T[]>,
  { bar, items, keyOf, forced, lost }: { bar: Ref<HTMLElement | null>; items: Ref<HTMLElement[]>; keyOf: (tool: T) => string; forced: () => boolean; lost: () => void },
): OneRow<T> {
  const count = ref(Infinity);
  const measuring = ref(false);
  const widths = new Map<string, number>();

  function measure(): void {
    for (const item of items.value) {
      const tool = tools.value.find((found) => found.id === item.dataset.toolId);
      if (tool) widths.set(keyOf(tool), item.offsetWidth);
    }
  }

  // Only a tool in the row has a width to read, so one not measured yet is drawn there first, before the browser paints.
  async function place(): Promise<void> {
    if (!bar.value?.clientWidth) return;
    measure();
    if (tools.value.some((tool) => !widths.has(keyOf(tool)))) {
      measuring.value = count.value !== Infinity;
      count.value = Infinity;
      await nextTick();
      if (!bar.value) return;
      measure();
    }
    const held = document.activeElement?.closest("[data-tool-id], [data-more]");
    const view = bar.value.querySelector<HTMLElement>('[role="group"]')!.offsetWidth + VIEW_MARGIN + GAP;
    count.value = fitting(tools.value.map((tool) => widths.get(keyOf(tool)) ?? 0), bar.value.clientWidth - view, MORE, GAP, forced());
    measuring.value = false;
    await nextTick();
    if (held && !held.isConnected) lost();
  }

  onMounted(place);
  watch(() => [forced(), ...tools.value.map(keyOf)].join("|"), place, { flush: "post" });
  useResizeObserver(computed(() => [bar.value, ...items.value]), () => void place());

  return { measuring, row: computed(() => tools.value.slice(0, count.value)), inMenu: computed(() => tools.value.slice(count.value)) };
}
