import { getLedger } from "@/api/corpus";

import type { Collection } from "./words";

// Why a saved query cannot run again: its collection has left the `.bib`. Null when it can, or when only the server can tell.
export async function goneFrom(collection: Collection): Promise<string | null> {
  if (collection === null) return null;
  try {
    const found = await getLedger({ collections: true });
    if (found.view !== "collections" || found.collections.some((entry) => entry.slug === collection.slug)) return null;
  } catch {
    return null;
  }
  return `The collection “${collection.name}” is no longer in your .bib, so this query was not run again. Its saved results are unchanged.`;
}
