import { getPayload } from "@/api/client";
import type { SpecAlignPayload } from "@/api/generated/draft/spec/align";
import validateAlign from "@/api/generated/draft/spec/align.validate.js";
import type { SpecShowPayload } from "@/api/generated/draft/spec/show";
import validateShow from "@/api/generated/draft/spec/show.validate.js";
import type { SpecStatusDocument } from "@/api/generated/draft/spec/status";
import validateStatus from "@/api/generated/draft/spec/status.validate.js";
import { at } from "@/api/steps";

export function getSpecStatus(query: Record<string, string>): Promise<SpecStatusDocument> {
  return getPayload(at("/api/draft/spec/status", query), validateStatus);
}

export function showSpec(book: string): Promise<SpecShowPayload> {
  return getPayload(at("/api/draft/spec/show", { book, text: "true" }), validateShow);
}

export function alignSpec(book: string): Promise<SpecAlignPayload> {
  return getPayload(at("/api/draft/spec/align", { book }), validateAlign);
}
