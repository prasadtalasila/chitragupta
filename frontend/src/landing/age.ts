const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

// "2d ago" from an ISO 8601 time; "never" for none.
export function ageOf(iso: string | null, now: number = Date.now()): string {
  if (iso === null) return "never";
  const passed = now - Date.parse(iso);
  if (Number.isNaN(passed)) return "at an unknown time";
  if (passed < MINUTE) return "just now";
  if (passed < HOUR) return `${Math.floor(passed / MINUTE)} min ago`;
  if (passed < DAY) return `${Math.floor(passed / HOUR)}h ago`;
  if (passed < 30 * DAY) return `${Math.floor(passed / DAY)}d ago`;
  if (passed < 365 * DAY) return `${Math.floor(passed / (30 * DAY))} mo ago`;
  return `${Math.floor(passed / (365 * DAY))} y ago`;
}
