// A draft's language as the lists offer it: the value is the tag written to scope.md.
export const LANGUAGES = [
  { tag: "en-GB", label: "British English (en-GB)" },
  { tag: "en-US", label: "American English (en-US)" },
  { tag: "en-IN", label: "Indian English (en-IN)" },
] as const;

// The last choice of each list. It is no language tag, so it is never one that a draft records.
export const OTHER = "Other…";
