import { type Ref, type ShallowRef, watch } from "vue";

import { type PreviewHost, useCiteHost } from "@/cards/sources/citeHost";
import type { SourcesContext } from "@/cards/sources/context";
import { useHidden } from "@/cards/sources/hidden";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import type { Editor } from "./codemirror";

// Edit view's citekeys. A dossier file has none. `root`: an element of the view that goes out of sight with it.
export function useCitekeys(sources: SourcesContext, view: ShallowRef<Editor | null>, root: Ref<HTMLElement | null>): PreviewHost {
  const { source } = sources;
  const host = useCiteHost(sources, () => view.value?.scroller ?? null);
  const ledger = useLedgerTitlesStore();

  function place(): void {
    const { payload } = sources;
    // Places found in other text than the base would open another sentence's passage.
    const same = payload?.fingerprint === source.expect;
    view.value?.cite(same ? payload!.sentences : [], ledger.keys ?? new Set());
  }

  if (!source.enabled) return host;
  useHidden(root, host.close);
  watch(view, (made) => made!.onCite({ point: host.pointCard, leave: host.leave, open: host.openCard, typed: host.close }));
  watch(() => [sources.payload, source.reads, ledger.keys], place);
  return host;
}
