import type { Picked } from "@/api/generated/api/picked";
import type { PickSection } from "@/api/generated/api/pick-targets";
import { readItem, storageOf, writeItem } from "@/lib/storage";

export const LAST_DRAFT = "chitragupta.pick.draft";
export const LAST_SECTIONS = "chitragupta.pick.sections";

function store(): Storage | null {
  return storageOf(window, "localStorage");
}

// The draft a pick goes to unless the person chooses another: the draft screen's, the agent's, then the last one used.
export function defaultDraft(screen: string | null, bound: string | null): string | null {
  return screen ?? bound ?? readItem(store(), LAST_DRAFT);
}

function sectionsUsed(): Record<string, string> {
  try {
    const found: unknown = JSON.parse(readItem(store(), LAST_SECTIONS) ?? "{}");
    return found && typeof found === "object" && !Array.isArray(found) ? (found as Record<string, string>) : {};
  } catch {
    return {};
  }
}

export function lastSection(draft: string): string | null {
  const found = sectionsUsed()[draft];
  return typeof found === "string" ? found : null;
}

export function remember(draft: string, heading: string): void {
  writeItem(store(), LAST_DRAFT, draft);
  writeItem(store(), LAST_SECTIONS, JSON.stringify({ ...sectionsUsed(), [draft]: heading }));
}

export function preselected(sections: readonly PickSection[], last: string | null): string | null {
  return sections.find((section) => section.heading === last)?.heading ?? sections[0]?.heading ?? null;
}

export function saidOf(picked: Picked): string {
  return picked.added ? `✓ Picked into §${picked.section} ${picked.heading}` : `Already picked under §${picked.section}: nothing added`;
}
