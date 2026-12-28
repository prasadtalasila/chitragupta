import type { LinkedTopics } from "@/api/generated/corpus/discover";

import type { Family } from "./query";

export interface LinkedTopic {
  label: string;
  // Null when nearness alone links the two.
  shared: number | null;
}

// Each linked topic once, in the kinds the Links filter keeps: those sharing most papers first, as the core orders them.
export function linkedTopics(linked: LinkedTopics, families: readonly Family[]): LinkedTopic[] {
  const found = new Map<string, LinkedTopic>();
  if (families.includes("overlap")) for (const { label, shared } of linked.overlap) found.set(label, { label, shared: shared.length });
  if (families.includes("semantic")) for (const { label } of linked.semantic) if (!found.has(label)) found.set(label, { label, shared: null });
  return [...found.values()].sort((a, b) => (b.shared ?? 0) - (a.shared ?? 0));
}
