import type { Run } from "@/workspace/catalogue";

export const CARDS_PATH = "/profiles/readers/cards";

export function cardPath(name: string): string {
  return `${CARDS_PATH}/${encodeURIComponent(name)}`;
}

export type ProfileGroup = "readers";

export const PROFILE_GROUPS: readonly { id: ProfileGroup; label: string }[] = [{ id: "readers", label: "Readers" }];

export const PROFILE_MENU: readonly { id: string; group: ProfileGroup; label: string; hint: string; path: string }[] = [
  { id: "cards", group: "readers", label: "Cards", hint: "What a draft is read with", path: CARDS_PATH },
];

// The read and write views each page is the webapp's home for.
export const PROFILE_RUNS: Readonly<Record<"cards" | "card", readonly Run[]>> = {
  cards: ["GET /api/profile/card/list", "POST /api/profile/card/copy"],
  card: ["GET /api/profile/card/show", "GET /api/profile/card/check", "POST /api/profile/card/delete"],
};
