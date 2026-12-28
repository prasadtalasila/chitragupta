import { getBlob, getPayload } from "@/api/client";
import type { PdfPayload } from "@/api/generated/corpus/pdf";
import validatePdf from "@/api/generated/corpus/pdf.validate.js";
import type { PaperDocument } from "@/api/generated/draft/paper";
import validatePaper from "@/api/generated/draft/paper.validate.js";
import type { Chosen } from "@/outputs/PdfTextLayer.vue";

// The route's bound is 512; the start of a longer selection finds the same passage.
const MAX_WORDS = 500;

export function getPdfInfo(citekey: string): Promise<PdfPayload> {
  return getPayload(`/api/corpus/pdf?${new URLSearchParams({ citekey })}`, validatePdf);
}

export function getPdf(citekey: string): Promise<Blob> {
  return getBlob(`/api/paper/pdf?${new URLSearchParams({ citekey })}`);
}

export function getAt(citekey: string, { page, points, words }: Chosen): Promise<PaperDocument> {
  const ask = new URLSearchParams({ citekey, page: String(page), words: words.slice(0, MAX_WORDS) });
  for (const point of points) ask.append("at", point.join(","));
  return getPayload(`/api/draft/paper?${ask}`, validatePaper);
}

export function getCited(citekey: string, passage: string): Promise<PaperDocument> {
  return getPayload(`/api/draft/paper?${new URLSearchParams({ citekey, passage })}`, validatePaper);
}
