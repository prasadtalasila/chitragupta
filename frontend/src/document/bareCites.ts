// The core's rules for a bare `@key`, in `core/markup/_pandoc_cites.py`.
export const PANDOC_KEY = String.raw`[\p{L}\p{N}_](?:[\p{L}\p{N}_]|-+(?=[\p{L}\p{N}_])|[:.#$%&+?<>~/](?=[\p{L}\p{N}_])|[:/](?=\/))*`;
// After a letter or digit it is an email address.
export const NOT_EMAIL = String.raw`(?<![\p{L}\p{N}])`;

// Whether an escape or a full stop before the @ stops it: a full stop does unless it is escaped or ends an ellipsis.
export function stopped(before: string): boolean {
  const [, slashes, stops] = /(\\*)(\.*)$/.exec(before)!;
  return (stops!.length - (slashes!.length % 2)) % 3 !== 0;
}
