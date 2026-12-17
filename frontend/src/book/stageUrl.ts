export type Stage = "outline" | "chapters" | "assemble";

const STOPS: Readonly<Record<Stage, string>> = { outline: "spec", chapters: "chapters", assemble: "assemble" };

export const STAGE_NAMES: Readonly<Record<Stage, string>> = { outline: "Outline", chapters: "Chapters", assemble: "Assemble" };

export function bookStageUrl(stage: Stage, book: string, unit?: string | null): string {
  const query = new URLSearchParams({ stop: STOPS[stage], ...(unit ? { unit } : {}) });
  return `/book/${book}?${query}`;
}
