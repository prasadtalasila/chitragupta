import type { SourcesPayload } from "@/api/generated/review/sources";

import type { useSourceRuns } from "./runs";

interface Watched {
  draft: string;
  views: ReadonlySet<{ eager: boolean }>;
  state: { payload: SourcesPayload | null };
  runs: ReturnType<typeof useSourceRuns>;
}

// The re-checks no save asked for.
export function useNudges({ draft, views, state, runs }: Watched): { nudge(): void; want(): void } {
  // For a report that is missing, or stale and not re-checked for this text yet, unless one is running.
  function send(): void {
    const { provenance_report, fingerprint } = state.payload!;
    const wanted = provenance_report === "missing" || (provenance_report === "stale" && runs.checked[draft] !== fingerprint);
    if (wanted && !runs.checking[draft]) void runs.recheck(draft, fingerprint);
  }

  // The author turned to a citation the report does not cover, whichever view it is in: once per text, so a check that
  // fails is not sent again by every hover.
  let asked: string | null = null;
  function want(): void {
    const found = state.payload;
    if (!found || runs.checking[draft] || found.provenance_report === "current" || asked === found.fingerprint) return;
    asked = found.fingerprint;
    send();
  }

  return { nudge: () => [...views].some((view) => view.eager) && send(), want };
}
