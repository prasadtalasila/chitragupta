import { saveDraftText } from "@/api/draftText";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import type { Editor } from "@/editor/codemirror";

import { FEEDBACK_NAME } from "./context";
import { acceptedOf, drop } from "./held";

// A Save that names the agent's rewrites in its text. Once it answers they are the draft's own words, and gone from
// the comments: not judged by whether the quote is still there, since a rewrite can keep the sentence it adds to.
export async function saveCrediting(editor: Editor, draft: string, text: string, expect: string): Promise<DraftSaved> {
  const accepted = acceptedOf(draft, (id, quote) => editor.reads(FEEDBACK_NAME, id, quote));
  const saved = await saveDraftText(draft, text, expect, accepted);
  drop(draft, accepted.map((one) => one.id));
  return saved;
}
