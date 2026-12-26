export const EDITED = "edited · checked when you save";
export const RECHECKING = "re-checking…";
export const ACCEPTED = "accepted, save to keep";
export const FIXED = "fixed, save to re-check";

// `unsaved`: the sentence differs from the file's. `saved`: it did before the last save, and is not checked since.
export function settledBy(unsaved: boolean, saved: boolean): string | null {
  if (unsaved) return EDITED;
  return saved ? RECHECKING : null;
}
