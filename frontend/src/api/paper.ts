import { getPayload } from "@/api/client";
import type { PaperPayload } from "@/api/generated/api/paper";
import validatePaper from "@/api/generated/api/paper.validate.js";

// A query, never a path segment: the core's citekey check sees the key byte for byte.
export function getPaper(citekey: string): Promise<PaperPayload> {
  return getPayload(`/api/paper?${new URLSearchParams({ citekey })}`, validatePaper);
}
