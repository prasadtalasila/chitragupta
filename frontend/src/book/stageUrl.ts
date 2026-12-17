export type Stage = "outline" | "chapters" | "assemble" | "read";

export const STAGES: readonly Stage[] = ["outline", "chapters", "assemble", "read"];

export const STAGE_NAMES: Readonly<Record<Stage, string>> = { outline: "Outline", chapters: "Chapters", assemble: "Assemble", read: "Read" };

export function bookStageUrl(stage: Stage, book: string, unit?: string | null): string {
  const query = new URLSearchParams({ stop: stage, ...(unit ? { unit } : {}) });
  return `/book/${book}?${query}`;
}
