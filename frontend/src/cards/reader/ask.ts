import { skillFor } from "@/agent/skill";
import type { GlossaryLine, ReaderFinding } from "@/api/generated/review/reader";

export function fixAsk(draft: string, { kind, line, quote, why, fix }: ReaderFinding): string {
  return [
    `Fix one finding of a read-through with the ${skillFor("draft-reviser")} skill.`,
    `Draft: ${draft}`,
    `Line: ${line}`,
    `Quote: ${quote}`,
    `Why: ${why}`,
    `Suggested words: ${fix}`,
    ...(kind === "correction" ? ["A model wrote this correction: check it before you change the text."] : []),
  ].join("\n");
}

export function glossaryAsk(draft: string, { term, definition, unit, title, sentence }: GlossaryLine): string {
  return [
    `Add one line to an earlier chapter's glossary with the ${skillFor("draft-reviser")} skill.`,
    `Chapter: ${title} (${unit}, in the folder of ${draft})`,
    `Term: ${term}`,
    `Definition: ${definition}`,
    `The chapter explains it here: ${sentence}`,
  ].join("\n");
}

export interface Reading {
  draft: string;
  card: string;
  part: string;
  alone: boolean;
}

export function readAsk({ draft, card, part, alone }: Reading): string {
  const asked = [`Read this draft as the reader on a card with the ${skillFor("reader-read-through")} skill.`, `Draft: ${draft}`, `Card: ${card}`, `Part: ${part}`];
  return [...asked, ...(alone ? ["Alone: yes"] : [])].join("\n");
}

// What the skill has a separate agent do, for a conversation that has done nothing else: the skill itself would start
// that agent, which OpenCode in the webapp may not. Kept as reader-read-through's SKILL.md words it.
export function readHere({ draft, card, part, alone }: Reading, dossier: string | null): string {
  return [
    "Read `.claude/skills/reader-read-through/references/reading.md` and do what it says.",
    `Draft: ${draft}`,
    ...(dossier ? [`Scope: ${dossier}/scope.md`] : []),
    `Card: ${card}`,
    `Part: ${part}`,
    `Alone: ${alone ? "yes" : "no"}`,
  ].join("\n");
}
