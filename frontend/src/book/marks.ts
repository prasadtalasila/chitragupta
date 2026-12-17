import type { ChapterRow, PipelineStop } from "@/api/generated/draft/spec/status";

import type { Mark } from "@/steps/marks";

export const STOP_MARKS: Readonly<Record<PipelineStop["state"], Mark>> = {
  done: { icon: "●", words: "done" },
  problems: { icon: "!", words: "has problems" },
  pending: { icon: "○", words: "pending" },
  changed: { icon: "!", words: "changed since sign-off" },
  current: { icon: "◉", words: "current" },
  blocked: { icon: "○", words: "blocked" },
  ready: { icon: "◎", words: "ready" },
  assembled: { icon: "●", words: "assembled" },
  stale: { icon: "!", words: "stale" },
  unrecorded: { icon: "◌", words: "not recorded" },
};

export const CHAPTER_MARKS: Readonly<Record<ChapterRow["state"], Mark>> = {
  accepted: { icon: "●", words: "accepted" },
  stale: { icon: "!", words: "stale" },
  unwritten: { icon: "○", words: "unwritten" },
  drafted: { icon: "◐", words: "drafted" },
};

export function stopName(stop: { label: string; state: PipelineStop["state"] }): string {
  return `${stop.label}, ${STOP_MARKS[stop.state].words}`;
}

export function chapterName(chapter: ChapterRow, index: number): string {
  return `Chapter ${index + 1}, ${chapter.title}, ${CHAPTER_MARKS[chapter.state].words}`;
}
