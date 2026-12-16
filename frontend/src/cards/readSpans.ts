import { ref, shallowRef } from "vue";

import type { Spans } from "./sources/context";
import type { CardRow, CardType, Claim } from "./types";

// Read view shows no unsaved text: a card is edited only when the cards were read from other text than it shows.
// Each card type's lines are its own, keyed `${owner}:${id}`: its sentence's first line, or with no span its
// citation's; an untracked type's row is at its own line. Rephrase is handed on with the card's type, for Edit view to select.
export function readSpans(rephrase: (claim: Claim) => void) {
  const revision = ref(0);
  const lines = shallowRef(new Map<string, { line: number; placed: boolean }>());
  const spans: Spans = {
    track(owner, rows) {
      const kept = [...lines.value].filter(([key]) => !key.startsWith(`${owner}:`));
      lines.value = new Map([...kept, ...rows.map((row) => [`${owner}:${row.id}`, { line: row.span?.from_line ?? row.line, placed: row.span !== null }] as const)]);
      revision.value++;
    },
    unsaved: () => false,
    saved: (owner, id) => !lines.value.get(`${owner}:${id}`)!.placed,
    selectClaim: (type, id) => rephrase({ type, id }),
  };
  const lineOf = (row: CardRow, type: CardType) => lines.value.get(`${type.name}:${row.id}`)?.line ?? row.line;
  return { revision, spans, lineOf };
}
