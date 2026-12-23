import { type ShallowRef, watch } from "vue";

import { OUTLINE_MD } from "@/outline/folds";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import type { Editor } from "./codemirror";

// Whether the file is an outline; one's editor is told the ledger's citekeys, now and after each sync.
export function useOutlineMarks(name: string | null, view: Readonly<ShallowRef<Editor | null>>): boolean {
  if (name !== OUTLINE_MD) return false;
  const ledger = useLedgerTitlesStore();
  void ledger.load();
  watch([view, () => ledger.keys], ([editor, keys]) => editor?.ledger(keys));
  return true;
}
