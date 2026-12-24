import type { Ref } from "vue";

import { useShellWidth } from "@/composables/useShellWidth";

// Told when the view's `root` goes out of sight but stays mounted, whichever tab or switch hid it.
export function useHidden(root: Ref<HTMLElement | null>, hidden: () => void): void {
  if (window.ResizeObserver) useShellWidth(root, (width) => width === 0 && hidden());
}
