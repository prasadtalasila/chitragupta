import { skillFor } from "@/agent/skill";
import { DRAFT_READER } from "@/stores/profile";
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

const opening = (card: string) => `Read this draft as ${card === DRAFT_READER ? "its own reader" : "the reader on a card"} with the ${skillFor("reader-read-through")} skill.`;
const OPENING_HERE = "Read `.claude/skills/reader-read-through/references/reading.md` and do what it says.";

// Whether a request is what the form writes and nothing more, so that stopping it stops only this reading.
export function onlyReading(request: string, { draft, card }: Pick<Reading, "draft" | "card">): boolean {
  const [first, ...lines] = request.trim().split("\n");
  const rest = lines.filter((line) => line !== `Draft: ${draft}` && line !== `Card: ${card}`);
  return (first === opening(card) || first === OPENING_HERE) && rest.length === lines.length - 2 && rest.every((line) => /^(Scope|Part|Alone): /.test(line));
}

export function readAsk({ draft, card, part, alone }: Reading): string {
  const asked = [opening(card), `Draft: ${draft}`, `Card: ${card}`, `Part: ${part}`];
  return [...asked, ...(alone ? ["Alone: yes"] : [])].join("\n");
}

// What the skill has a separate agent do, for a conversation that has done nothing else: the skill itself would start
// that agent, which OpenCode in the webapp may not. Kept as reader-read-through's SKILL.md words it.
export function readHere({ draft, card, part, alone }: Reading, dossier: string | null): string {
  return [
    OPENING_HERE,
    `Draft: ${draft}`,
    ...(dossier ? [`Scope: ${dossier}/scope.md`] : []),
    `Card: ${card}`,
    `Part: ${part}`,
    `Alone: ${alone ? "yes" : "no"}`,
  ].join("\n");
}
