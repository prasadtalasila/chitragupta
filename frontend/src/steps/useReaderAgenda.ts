import { onScopeDispose, type Ref, watch } from "vue";

import type { AgendaEntry } from "@/api/generated/draft/dossier/status";
import { fileAgenda, getReading } from "@/api/reader";
import { useOutsideChanges } from "@/cards/outside";
import { WAITED } from "@/cards/reader/reads";
import { patiently } from "@/cards/runs";

const isReaders = (kind: string) => kind.startsWith("reader-");

// The filed agenda lists the reader findings that were open when it was filed. A word marked in an earlier chapter, or
// that chapter moved in the outline, opens and settles some since, so the agenda is filed once more when the two differ.
export function useReaderAgenda(draft: () => string, agenda: () => AgendaEntry | null, busy: Ref<boolean>, filed: () => void): void {
  let over = false;
  // What the agenda was last filed for: a difference that filing does not settle is left.
  let tried: string | null = null;
  onScopeDispose(() => (over = true));

  async function look(): Promise<void> {
    const [asked, now] = [draft(), agenda()];
    const wanted = () => !over && draft() === asked && agenda()?.filed_at === now?.filed_at;
    if (!now) return;
    const found = await patiently(() => getReading(asked), wanted, WAITED).catch(() => null);
    if (!found || !wanted() || busy.value) return;
    const shut = new Set([...found.gone, ...Object.keys(found.settled)]);
    const open = [...new Set(found.findings.map((one) => one.id).filter((id) => !shut.has(id)))].sort().join();
    const listed = now.items.filter((item) => isReaders(item.class)).map((item) => item.id).sort().join();
    if (open === listed || tried === `${asked} ${open}`) return;
    tried = `${asked} ${open}`;
    busy.value = true;
    try {
      await fileAgenda(asked);
      if (!over) filed();
    } catch {
      // The agenda stays as it was filed, and its own Run files it again.
    } finally {
      busy.value = false;
    }
  }

  watch([draft, () => agenda()?.filed_at], () => void look(), { immediate: true });
  onScopeDispose(useOutsideChanges({ get draft() { return draft(); }, enabled: true }, ["reader"], () => void look()));
}
