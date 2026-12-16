import type { PaperPassage } from "@/api/generated/api/paper";

// The core's `passage_digest`, as `@/api/picks` computes it; importing that module would move the outline's code
// into a chunk of its own, and the first-load JS with it.
async function digestOf(text: string): Promise<string> {
  const hashed = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(hashed)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

// The passage whose text has this digest, as the core names it; the index the core found is only tried first, since
// a paper parsed again may hold the passage elsewhere or not at all.
export async function locate(passages: readonly PaperPassage[], digest: string, hint: number | null): Promise<number | null> {
  if (hint !== null && hint < passages.length && (await digestOf(passages[hint]!.text)) === digest) return hint;
  const index = (await Promise.all(passages.map((passage) => digestOf(passage.text)))).indexOf(digest);
  return index === -1 ? null : index;
}
