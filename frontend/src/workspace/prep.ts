import { GENRES } from "@/landing/genres";

export function titleOnly(text: string): boolean {
  return text.split("\n").filter((line) => line.trim() !== "").length === 1;
}

export function genreOf(scope: string): string | null {
  return /^- genre:[ \t]*(\S+)/m.exec(scope)?.[1] ?? null;
}

export function topicOf(steering: string): string | null {
  const found = [...steering.matchAll(/^- Topic:[ \t]*(.*?)(?:[ \t]+\(\d{4}-\d\d-\d\d\))?[ \t]*$/gm)];
  return found.at(-1)?.[1] || null;
}

export function handRequest(draft: string, genre: string, topic: string | null): string | null {
  const found = GENRES.find((each) => each.id === genre);
  if (!found) return null;
  return `Start a ${found.label} in ${draft} with the ${found.skill} skill.${topic ? ` Topic: ${topic}.` : ""}`;
}
