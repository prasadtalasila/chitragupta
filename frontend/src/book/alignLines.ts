import type { ChapterAligned, SpecAlignPayload } from "@/api/generated/draft/spec/align";

function alignedLines(chapter: ChapterAligned): string[] {
  const lines = [
    ...chapter.not_authored.map((title) => `  not authored: ${title}`),
    ...chapter.not_declared.map((title) => `  not declared: ${title}`),
    ...chapter.renamed.map(([declared, authored]) => `  renamed: ${declared} -> ${authored}`),
  ];
  if (chapter.out_of_order) lines.push("  out of order: the sections are all here, in a different sequence.");
  return chapter.findings ? lines : [...lines, "  aligned."];
}

// The chapter's own draft path is left out: the Book screen names chapters by title.
export function alignLines(payload: SpecAlignPayload): string[] {
  return payload.chapters.flatMap((chapter) => {
    const head = `${chapter.id}: ${chapter.title}`;
    if (!chapter.section_described) return [head, "  described at chapter level; nothing to align."];
    return [head, ...(chapter.written ? alignedLines(chapter) : ["  not written yet."])];
  });
}
