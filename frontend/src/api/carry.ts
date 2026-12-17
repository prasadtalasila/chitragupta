import { getPayload, postJson } from "@/api/client";
import type { Carried } from "@/api/generated/api/carried";
import validateCarried from "@/api/generated/api/carried.validate.js";
import type { CarryList } from "@/api/generated/api/carry-list";
import validateList from "@/api/generated/api/carry-list.validate.js";
import type { CarryTargets } from "@/api/generated/api/carry-targets";
import validateTargets from "@/api/generated/api/carry-targets.validate.js";
import type { CarryUndone } from "@/api/generated/api/carry-undone";
import validateUndone from "@/api/generated/api/carry-undone.validate.js";
import type { CarryPayload } from "@/api/generated/draft/carry";
import validatePlan from "@/api/generated/draft/carry.validate.js";
import { at } from "@/api/steps";

export type Answer = "on_clash" | "on_ref" | "on_left_ref" | "on_duplicate_figure" | "on_math_conflict";

export interface CarryBody {
  source: string;
  target: string;
  section?: string;
  blocks?: string;
  before?: string;
  end?: boolean;
  move: boolean;
  add_to_spec?: boolean;
  answers: Partial<Record<Answer, string>>;
  refs: Record<string, string>;
}

function sent({ answers, ...body }: CarryBody): Record<string, unknown> {
  return { ...body, ...answers };
}

export function getCarryTargets(draft: string): Promise<CarryTargets> {
  return getPayload(at("/api/draft/carry/targets", { draft }), validateTargets);
}

export async function planCarry(body: CarryBody): Promise<CarryPayload> {
  return (await postJson("/api/draft/carry/plan", sent(body), validatePlan))!;
}

// The server plans again from the same selection and answers, and refuses (409) if anything the plan read has moved
// or the plan it makes is not the one shown.
export async function applyCarry(body: CarryBody, { expect, plan_digest }: Pick<CarryPayload, "expect" | "plan_digest">): Promise<Carried> {
  return (await postJson("/api/draft/carry/apply", { ...sent(body), expect, plan_digest }, validateCarried))!;
}

export function listCarries(draft: string): Promise<CarryList> {
  return getPayload(at("/api/draft/carry/list", { draft }), validateList);
}

export async function undoCarry(draft: string, carry: string): Promise<CarryUndone> {
  return (await postJson("/api/draft/carry/undo", { draft, carry }, validateUndone))!;
}
