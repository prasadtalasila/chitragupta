import { getPayload } from "@/api/client";
import type { ReviewFiles } from "@/api/generated/api/review-files";
import validateFiles from "@/api/generated/api/review-files.validate.js";
import type { ReviewIndex } from "@/api/generated/api/review-index";
import validateIndex from "@/api/generated/api/review-index.validate.js";
import { at } from "@/api/steps";

export function getReviewFiles(draft: string): Promise<ReviewFiles> {
  return getPayload(at("/api/review/files", { draft }), validateFiles);
}

export function getReviewIndex(): Promise<ReviewIndex> {
  return getPayload("/api/review/index", validateIndex);
}
