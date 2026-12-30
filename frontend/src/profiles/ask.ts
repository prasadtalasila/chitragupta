import { skillFor } from "@/agent/skill";

export function cardFile(name: string): string {
  return `content/profiles/readers/cards/${name}.md`;
}

export function newCardAsk(reader: string): string {
  return [`Write a new reader card with the ${skillFor("reader-card-writer")} skill.`, `The reader: ${reader.trim()}`].join("\n");
}

// Ends where the person says what to change.
export function reviseAsk(name: string): string {
  return [`Revise the reader card ${name} with the ${skillFor("reader-card-writer")} skill.`, `File: ${cardFile(name)}`, "What to change: "].join("\n");
}
