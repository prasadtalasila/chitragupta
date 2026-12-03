import { onBeforeUnmount, onMounted } from "vue";

import { type Action, match, platformOf } from "@/keys/shortcuts";

// One listener, in the capture phase, so a shortcut works inside a text box too.
export function useShortcuts(handle: (action: Action, event: KeyboardEvent) => boolean): void {
  const platform = platformOf(navigator);
  const listener = (event: KeyboardEvent) => {
    const action = match(event, platform);
    if (action !== null && handle(action, event)) event.preventDefault();
  };
  onMounted(() => window.addEventListener("keydown", listener, { capture: true }));
  onBeforeUnmount(() => window.removeEventListener("keydown", listener, { capture: true }));
}
