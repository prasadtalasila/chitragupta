import { reactive } from "vue";

import type { SearchHit } from "@/api/generated/draft/retrieve/search";
import { loadProblem } from "@/api/problems";
import { searchPassages } from "@/api/uncited";

// Null hits while the search runs.
interface Found {
  hits: SearchHit[] | null;
  problem: string | null;
}

const OFFLINE = "The server is not answering.";

// Find a source, for each card of one type, by the card's key.
export function useFindSource(latex: () => boolean) {
  const own = reactive({ found: {} as Record<string, Found>, copied: null as string | null, copyProblem: null as string | null });

  // The sentence alone, through the read-only search: nothing is logged and every key offered is the ledger's.
  async function find(key: string, sentence: string): Promise<void> {
    own.found[key] = { hits: null, problem: null };
    try {
      own.found[key] = { hits: (await searchPassages(sentence)).results, problem: null };
    } catch (error) {
      own.found[key] = { hits: [], problem: loadProblem(error, "list") ?? OFFLINE };
    }
  }

  const citation = (citekey: string) => (latex() ? `\\citep{${citekey}}` : `[@${citekey}]`);
  async function copy(citekey: string): Promise<void> {
    own.copyProblem = null;
    try {
      await navigator.clipboard.writeText(citation(citekey));
      own.copied = citekey;
    } catch {
      own.copied = null;
      own.copyProblem = `The browser would not copy to the clipboard: copy ${citation(citekey)} by hand.`;
    }
  }

  return Object.assign(own, { find, citation, copy });
}

export type SourceFinder = ReturnType<typeof useFindSource>;
