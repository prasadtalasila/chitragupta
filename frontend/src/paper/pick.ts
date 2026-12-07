import type { Picked } from "@/api/generated/api/picked";

export function saidOf(picked: Picked): string {
  return picked.added ? `✓ Picked into §${picked.section} ${picked.heading}` : `Already picked under §${picked.section}: nothing added`;
}
