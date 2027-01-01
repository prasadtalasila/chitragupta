import listed from "./languages.json";

// The languages the style check has rules for, as the lists offer them: the value is the tag written to scope.md.
export const LANGUAGES: readonly { tag: string; label: string }[] = listed;
