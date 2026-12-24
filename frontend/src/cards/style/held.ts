// A fix the person applied, as a Save names it. `replacement`: the rule's own word, "" for a removal.
export interface SavedFix {
  id: string;
  rule: string;
  match: string;
  replacement: string;
}

// The server's bounds. It refuses a whole Save for one fix outside them.
const MOST = 200;
const LONGEST = 200;

// Each draft's fixes, in this page's memory alone: closing an editor keeps them and a reload ends them.
const held = new Map<string, SavedFix[]>();

export function fixesOf(draft: string): SavedFix[] {
  return held.get(draft) ?? [];
}

const taken = (fix: SavedFix) => fix.match.trim() !== "" && Object.values(fix).every((text) => text.length <= LONGEST && !/[\p{Cc}\u2028\u2029]/u.test(text));

// One undone in the editor stays: the server records only those the saved text shows.
export function keepFix(draft: string, fix: SavedFix): void {
  if (taken(fix)) held.set(draft, [...fixesOf(draft).filter((one) => one.id !== fix.id), fix].slice(-MOST));
}

export function dropFixes(draft: string, ids: readonly string[]): void {
  held.set(draft, fixesOf(draft).filter((one) => !ids.includes(one.id)));
}

export function forgetFixes(draft: string): void {
  held.delete(draft);
}
