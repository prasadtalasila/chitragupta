import type { AuthoredResult } from "@/api/generated/api/authored";
import type { GatePayload } from "@/api/generated/draft/gate";

// The core's words for drafts that do not pass; a passing one needs none.
function failing({ files, problem }: GatePayload): (string | null)[] {
  return [problem, ...files.filter((file) => !file.ok || problem).map((file) => (files.length > 1 ? `${file.path}: ${file.said}` : file.said))];
}

// What a write's answer adds to "Done": the core's notes, then what the check found.
export function wordsOf({ payload, gate }: AuthoredResult): string[] {
  return [...(payload.notes as string[]), ...(gate ? failing(gate as GatePayload) : [])].filter((words) => words !== null);
}
