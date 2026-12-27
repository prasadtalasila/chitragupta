import type { LinkedTopics } from "@/api/generated/corpus/discover";

import type { Family } from "./query";

// Each linked topic and how the core linked it, in the families the Edges choice keeps.
export function linksBy(linked: LinkedTopics, families: readonly Family[]): Map<string, string[]> {
  const says: Readonly<Record<Family, [string, string][]>> = {
    overlap: linked.overlap.map(({ label, shared }) => [label, `shares ${shared.length} paper${shared.length === 1 ? "" : "s"}`]),
    semantic: linked.semantic.map(({ label }) => [label, "close in meaning"]),
  };
  const found = new Map<string, string[]>();
  for (const [label, said] of families.flatMap((family) => says[family])) found.set(label, [...(found.get(label) ?? []), said]);
  return found;
}
