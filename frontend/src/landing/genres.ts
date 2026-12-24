import listed from "./genres.json";

export interface Genre {
  id: string;
  label: string;
  hint: string;
  suffix: string;
  skill: string;
  figures: boolean;
  style: boolean;
  // Whether the agent can write its points first, for the author to cut and reorder.
  skeleton: boolean;
}

export const GENRES: readonly Genre[] = listed;

export function genreLabel(id: string | null): string {
  return GENRES.find((genre) => genre.id === id)?.label ?? id ?? "No genre recorded";
}
