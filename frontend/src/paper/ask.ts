import type { PaperPayload } from "@/api/generated/api/paper";

function whereOf(payload: PaperPayload, index: number): string {
  const page = payload.passages[index]!.page;
  const where = page === null ? "page unknown" : `page ${page}`;
  if (payload.source === "pages") return `${where} (whole page, not quotable)`;
  return `${where} (passage ${index + 1} of ${payload.passages.length}, ${payload.source})`;
}

// The whole passage, byte for byte, as a quote: no fence, since a passage holding one would close it.
export function askBlock(payload: PaperPayload, index: number): string {
  const quoted = payload.passages[index]!.text.split("\n").map((line) => `> ${line}`);
  return `From ${payload.citekey}, ${whereOf(payload, index)}:\n\n${quoted.join("\n")}\n\n`;
}
