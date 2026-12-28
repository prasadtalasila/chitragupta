import { getPayload } from "@/api/client";
import type { ReviewResultsPayload } from "@/api/generated/review/results";
import validateResults from "@/api/generated/review/results.validate.js";
import { at } from "@/api/steps";

// Every check's filed result; `aid` is the one whose findings come with it, and the core refuses one the draft has not.
export function getResults(draft: string, aid: string | null): Promise<ReviewResultsPayload> {
  return getPayload(at("/api/review/results", aid === null ? { draft } : { draft, aid }), validateResults);
}
