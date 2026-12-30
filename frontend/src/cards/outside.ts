import { getReviewFiles } from "@/api/reviewFiles";
import { useLookAgain } from "@/composables/useLookAgain";

export { EVERY } from "@/composables/useLookAgain";

// The draft, its `kinds` of report or the words its reader knows changed without this page: asked of this draft's review index (staleness
// by modification time) each time useLookAgain looks; a change from the last answer reads the cards again. Run in the
// cards' own scope; the returned function stops the timer.
export function useOutsideChanges(source: { draft: string; enabled: boolean }, kinds: readonly string[], changed: () => void): () => void {
  let seen: string | null = null;

  async function look(): Promise<void> {
    if (!source.enabled) return;
    const files = await getReviewFiles(source.draft).catch(() => null);
    if (!files) return;
    const now = JSON.stringify(files.reports.filter((report) => kinds.includes(report.kind)).map((report) => [report.kind, report.modified, report.stale, report.answers]));
    if (seen !== null && now !== seen) changed();
    seen = now;
  }

  void look();
  return useLookAgain(look);
}
