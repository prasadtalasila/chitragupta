// Unsaved text kept when an editor is taken down, as by a change of tier, and given back when it opens again.
export const buffers = new Map<string, { text: string; expect: string }>();

export function bufferKey(draft: string, name?: string | null): string {
  return `${draft}\n${name ?? ""}`;
}
