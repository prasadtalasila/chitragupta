import type { Shortcut } from "@/keys/shortcuts";

// Listed by the shortcut dialog only, so it ships in that lazy chunk; the panel matches the chord in ./chord.ts.
export const CARD_SHORTCUT: Shortcut = { group: "Drafts", keys: "Ctrl+Shift+7", description: "Hide or show the cards beside the draft, in Edit or Read" };
