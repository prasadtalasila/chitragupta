import { saveDraftText } from "@/api/draftText";
import type { DraftSaved } from "@/api/generated/api/draft-saved";

import * as comments from "./feedback/held";
import * as threads from "./rewrite/held";
import { dropFixes, fixesOf } from "./style/held";

// A Save that names the agent's rewrites and the person's style fixes in its text. Once it answers the rewrites are the
// draft's own words, and gone from the cards: not judged by whether the quote is still there, since a rewrite can keep
// the sentence it adds to.
export async function saveCrediting(draft: string, text: string, expect: string): Promise<DraftSaved> {
  const commented = comments.acceptedOf(draft);
  const threaded = threads.acceptedThreads(draft);
  const fixed = fixesOf(draft);
  const saved = await saveDraftText(draft, text, expect, [...commented, ...threaded.map((one) => one.sent)], fixed);
  comments.drop(draft, commented.map((one) => one.id));
  threads.drop(draft, threaded.map((one) => one.thread));
  dropFixes(draft, fixed.map((one) => one.id));
  return saved;
}
