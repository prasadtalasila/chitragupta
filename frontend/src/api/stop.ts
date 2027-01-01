import { postJson } from "@/api/client";

// Stops the draft's check that waits or runs; a check that has answered is left alone.
export async function stopCheck(draft: string, aid: string): Promise<void> {
  await postJson("/api/review/stop", { draft, aid });
}
