import { getPayload, postJson } from "@/api/client";
import type { DossierDropPickPayload } from "@/api/generated/draft/dossier/drop-pick";
import validateDropped from "@/api/generated/draft/dossier/drop-pick.validate.js";
import type { DossierPointsPayload } from "@/api/generated/draft/dossier/points";
import validatePoints from "@/api/generated/draft/dossier/points.validate.js";
import type { SkeletonKept } from "@/api/generated/api/skeleton-kept";
import validateKept from "@/api/generated/api/skeleton-kept.validate.js";
import { confirmed } from "@/api/draftText";
import { at } from "@/api/steps";

export type Points = DossierPointsPayload;
export type Point = Points["entries"][number];
export type HeadingMismatch = Points["heading_mismatches"][number];
export type UnusedPick = Points["unused_picks"][number];
export type Answer = "same" | "cut";

export function getPoints(draft: string): Promise<Points> {
  return getPayload(at("/api/draft/dossier/points", { draft }), validatePoints);
}

export async function keepSkeleton(draft: string, expect: string): Promise<SkeletonKept> {
  return (await postJson("/api/draft/dossier/skeleton/keep", { draft, expect }, validateKept))!;
}

export function settlePoint(draft: string, id: string, answer: Answer): Promise<Points> {
  return confirmed("/api/draft/dossier/points/settle", { draft, settle: [[id, answer]] }, validatePoints);
}

export const DROP_PICK = "/api/draft/dossier/drop-pick/apply";

// The person has confirmed it in a dialog of its own, which shows the skeleton's line beside the outline's.
export async function dropPick(body: Record<string, unknown>, expect: string): Promise<DossierDropPickPayload> {
  const { postAuthored } = await import("@/api/authored");
  const { payload } = await postAuthored(DROP_PICK, body, expect);
  validateDropped(payload);
  return payload as unknown as DossierDropPickPayload;
}
