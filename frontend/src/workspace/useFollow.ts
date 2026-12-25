import { onBeforeUnmount, type Ref } from "vue";

export interface Scrolling {
  topLine(): number;
  scrollToLine(line: number): void;
}

// The followed side's scroll events arrive a frame or more later; taken as the person's, they snap the other side back.
// One that still shows the line it was put at is an echo however late it comes, as a slow browser's can.
const ECHO_MS = 150;

// Side by side, one half scrolled by the person takes the other with it.
export function useFollow(sideBySide: Ref<boolean>): (from: Scrolling | null, to: Scrolling | null) => void {
  let echo: { side: Scrolling; line: number; fresh: boolean } | null = null;
  let quiet: ReturnType<typeof setTimeout> | undefined;
  onBeforeUnmount(() => clearTimeout(quiet));
  return (from, to) => {
    if (!sideBySide.value || !from || !to || (from === echo?.side && (echo.fresh || from.topLine() === echo.line))) return;
    to.scrollToLine(from.topLine());
    const put = (echo = { side: to, line: to.topLine(), fresh: true as boolean });
    clearTimeout(quiet);
    quiet = setTimeout(() => (put.fresh = false), ECHO_MS);
  };
}
