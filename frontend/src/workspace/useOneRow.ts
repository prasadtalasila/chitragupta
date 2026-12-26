import { useResizeObserver } from "@vueuse/core";
import { computed, type ComputedRef, nextTick, onMounted, type Ref, ref, watch } from "vue";

import { fitting, taken } from "./fit";

const GAP = 4;
const VIEW_MARGIN = 8;
const MORE = 44;

interface OneRow<T> {
  row: ComputedRef<T[]>;
  inMenu: ComputedRef<T[]>;
  // Every tool is in the row to be measured: a menu taken down now would drop its focus.
  measuring: Ref<boolean>;
  // There is room for every tool and `spare` too.
  roomy: Ref<boolean>;
}

interface Options<T> {
  bar: Ref<HTMLElement | null>;
  items: Ref<HTMLElement[]>;
  keyOf: (tool: T) => string;
  forced: () => boolean;
  lost: () => void;
  gap?: number;
  room?: (bar: HTMLElement) => number;
  spare?: () => number;
  also?: () => string;
}

// Beside the draft toolbar's view switch.
const besideView = (bar: HTMLElement) => bar.clientWidth - bar.querySelector<HTMLElement>('[role="group"]')!.offsetWidth - VIEW_MARGIN - GAP;

// Splits a toolbar's tools into those its one row has room for, from the left, and those left for its menu. Each of
// `items` carries its tool's data-tool-id. `room`: the px the tools may take. `spare`: the px of what is shown only
// beside every tool, measured again when `also` changes. `keyOf`: a tool whose words change is
// as wide as its new words, so its width is kept under them. `lost`: what held the focus, a tool or the menu, is gone from the row.
export function useOneRow<T extends { id: string }>(
  tools: ComputedRef<T[]>,
  { bar, items, keyOf, forced, lost, gap = GAP, room = besideView, spare = () => 0, also = () => "" }: Options<T>,
): OneRow<T> {
  const count = ref(Infinity);
  const measuring = ref(false);
  const roomy = ref(true);
  const widths = new Map<string, number>();

  function measure(): void {
    for (const tool of tools.value) {
      const item = items.value.find((found) => found.dataset.toolId === tool.id);
      if (item) widths.set(keyOf(tool), item.offsetWidth);
    }
  }

  // Only a tool in the row has a width to read, so one not measured yet is drawn there first, before the browser paints.
  async function place(): Promise<void> {
    const shown = bar.value;
    if (!shown?.clientWidth) return;
    measure();
    if (tools.value.some((tool) => !widths.has(keyOf(tool)))) {
      measuring.value = count.value !== Infinity;
      count.value = Infinity;
      await nextTick();
      measure();
    }
    const held = document.activeElement?.closest("[data-tool-id], [data-more], [data-more-menu]");
    const [taking, free] = [tools.value.map((tool) => widths.get(keyOf(tool))!), room(shown)];
    count.value = fitting(taking, free, MORE, gap, forced());
    roomy.value = taken(taking, taking.length, gap) + spare() <= free;
    measuring.value = false;
    await nextTick();
    if (held && !held.isConnected && shown.isConnected) lost();
  }

  onMounted(place);
  watch(() => [forced(), also(), ...tools.value.map(keyOf)].join("|"), place, { flush: "post" });
  useResizeObserver(computed(() => [bar.value, ...items.value]), () => void place());

  return { measuring, roomy, row: computed(() => tools.value.slice(0, count.value)), inMenu: computed(() => tools.value.slice(count.value)) };
}
