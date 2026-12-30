import { skillFor } from "@/agent/skill";
import { GENRES } from "@/landing/genres";

export function titleOnly(text: string): boolean {
  return text.split("\n").filter((line) => line.trim() !== "").length === 1;
}

export function genreOf(scope: string): string | null {
  return /^- genre:[ \t]*(\S+)/m.exec(scope.replace(/^## [^]*/m, ""))?.[1] ?? null;
}

export function topicOf(steering: string): string | null {
  const found = [...steering.matchAll(/^- Topic:[ \t]*(.*?)(?:[ \t]+\(\d{4}-\d\d-\d\d\))?[ \t]*$/gm)];
  return found.at(-1)?.[1] || null;
}

// A planned skeleton is asked for from its own skill, which stops once the points are written.
export function handRequest(draft: string, genre: string, topic: string | null, planned = false): string | null {
  const found = GENRES.find((each) => each.id === genre);
  if (!found) return null;
  const asked = planned ? `Write the skeleton of a ${found.label} in` : `Start a ${found.label} in`;
  return `${asked} ${draft} with the ${skillFor(planned ? "skeleton-writer" : found.skill)} skill.${topic ? ` Topic: ${topic}.` : ""}`;
}
