import type { Shortcut } from "@/keys/shortcuts";

// Kept out of SHORTCUTS, which ships in the initial bundle; the panel matches it against its own keydowns.
export const CARD_KEYS: readonly Shortcut[] = [{ action: "cards", keys: "Alt+C", description: "Hide or show the cards beside the draft", code: "KeyC", alt: true }];
