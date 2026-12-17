export type Stage = "outline" | "chapters" | "assemble";

export const STAGES: readonly Stage[] = ["outline", "chapters", "assemble"];

export const STAGE_NAMES: Readonly<Record<Stage, string>> = { outline: "Outline", chapters: "Chapters", assemble: "Assemble" };

export function bookStageUrl(stage: Stage, book: string, unit?: string | null): string {
  const query = new URLSearchParams({ stop: stage, ...(unit ? { unit } : {}) });
  return `/book/${book}?${query}`;
}
