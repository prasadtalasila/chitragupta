import { defaults, FAMILIES, ORIGINS, PATH_TITLES, type TopicsSettings } from "./query";

export type FilterName = "steps" | "topics" | "links" | "papers";

export interface Chip {
  name: FilterName;
  label: string;
  text: string;
}

// What each filter that is set says of itself. Steps count from a chosen topic, so without one they say nothing.
export function chipsOf(settings: TopicsSettings): Chip[] {
  const { pins, hops, origins, families, papers } = settings;
  return [
    ...(pins.length && hops !== "1" ? [{ name: "steps", label: "Steps", text: hops === "all" ? "Steps: all" : `Steps: ${hops}` } as const] : []),
    ...(origins.length < ORIGINS.length ? [{ name: "topics", label: "Topics", text: `Topics: ${origins.join(" or ")}` } as const] : []),
    ...(families.length < FAMILIES.length ? [{ name: "links", label: "Links", text: `Links: ${PATH_TITLES[families[0]!]}` } as const] : []),
    ...(papers > 1 ? [{ name: "papers", label: "Papers", text: `Papers: ≥ ${papers}` } as const] : []),
  ];
}

// The settings that take one filter back.
export function without(name: FilterName): Partial<TopicsSettings> {
  const start = defaults();
  return { steps: { hops: start.hops }, topics: { origins: start.origins }, links: { families: start.families }, papers: { papers: start.papers } }[name];
}
