import type { PaperPayload } from "@/api/generated/api/paper";
import { askBlock } from "@/paper/ask";

import { useFillPrompt } from "./useFillPrompt";

export function useAskAgent(): (payload: PaperPayload, index: number) => Promise<void> {
  const fill = useFillPrompt();
  return (payload, index) => fill(askBlock(payload, index), "Passage added to the prompt");
}
