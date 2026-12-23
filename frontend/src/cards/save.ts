import { saveDraftText } from "@/api/draftText";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import type { Editor } from "@/editor/codemirror";

import { FEEDBACK_NAME } from "./feedback/context";
import * as comments from "./feedback/held";
import { REWRITE_NAME } from "./rewrite/context";
import * as threads from "./rewrite/held";

// A Save that names the agent's rewrites in its text. Once it answers they are the draft's own words, and gone from
// the cards: not judged by whether the quote is still there, since a rewrite can keep the sentence it adds to.
export async function saveCrediting(editor: Editor, draft: string, text: string, expect: string): Promise<DraftSaved> {
  const commented = comments.acceptedOf(draft, (id, quote) => editor.reads(FEEDBACK_NAME, id, quote));
  const threaded = threads.acceptedThreads(draft, (id, quote) => editor.reads(REWRITE_NAME, id, quote));
  const saved = await saveDraftText(draft, text, expect, [...commented, ...threaded.map((one) => one.sent)]);
  comments.drop(draft, commented.map((one) => one.id));
  threads.drop(draft, threaded.map((one) => one.thread));
  return saved;
}
