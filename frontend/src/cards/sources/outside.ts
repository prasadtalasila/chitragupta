import { useEventListener } from "@vueuse/core";
import { computed, watch } from "vue";

import { getReviewFiles } from "@/api/reviewFiles";
import { useAgentStore } from "@/stores/agent";

export const EVERY = 30_000;

const KINDS = ["provenance", "support"];

// The draft or its reports changed without this page: the agent, another editor, the CLI. Asked of this draft's
// review index (#1452's staleness, by modification time) when the window comes back, every 30 s while the page is
// shown, and at the end of each agent turn; a change from the last answer reads the cards again. Run in the cards'
// own scope, which stops the listeners; the returned function stops the timer.
export function useOutsideChanges(source: { draft: string; enabled: boolean }, changed: () => void): () => void {
  const agent = useAgentStore();
  let seen: string | null = null;

  async function look(): Promise<void> {
    if (!source.enabled) return;
    const files = await getReviewFiles(source.draft).catch(() => null);
    if (!files) return;
    const now = JSON.stringify(files.reports.filter((report) => KINDS.includes(report.kind)).map((report) => [report.kind, report.modified, report.stale]));
    if (seen !== null && now !== seen) changed();
    seen = now;
  }

  void look();
  useEventListener(window, "focus", () => void look());
  // Not vueuse's useIntervalFn: every vueuse function the app uses ships in the initial bundle.
  const timer = setInterval(() => document.visibilityState === "visible" && void look(), EVERY);

  const ends = computed(() => agent.items.filter((item) => item.kind === "end").length);
  watch(ends, () => void look());
  return () => clearInterval(timer);
}
