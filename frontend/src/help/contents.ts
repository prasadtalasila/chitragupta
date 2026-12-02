export interface HelpPage {
  title: string;
  slug: string;
}

export interface HelpSection {
  title: string;
  children: HelpEntry[];
}

export type HelpEntry = HelpPage | HelpSection;

const SLUG = /^[a-z0-9-]+$/;

function isEntry(entry: unknown): entry is HelpEntry {
  const { title, slug, children } = (entry ?? {}) as Partial<HelpPage & HelpSection>;
  if (typeof title !== "string") return false;
  if (typeof slug === "string") return SLUG.test(slug) && children === undefined;
  return isContents(children);
}

// The build writes help/index.json; it is read through this, like every other body.
export function isContents(doc: unknown): doc is HelpEntry[] {
  return Array.isArray(doc) && doc.every(isEntry);
}

export function titleOf(entries: readonly HelpEntry[], slug: string): string | undefined {
  for (const entry of entries) {
    const found = "slug" in entry ? (entry.slug === slug ? entry.title : undefined) : titleOf(entry.children, slug);
    if (found !== undefined) return found;
  }
  return undefined;
}
