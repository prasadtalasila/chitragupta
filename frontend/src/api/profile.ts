import { getPayload, postJson } from "@/api/client";
import type { ProblemRow } from "@/api/generated/api/card-problems";
import validateProblems from "@/api/generated/api/card-problems.validate.js";
import type { CardSaved } from "@/api/generated/api/card-saved";
import validateSaved from "@/api/generated/api/card-saved.validate.js";
import validateCheck from "@/api/generated/profile/card/check.validate.js";
import type { CardListPayload } from "@/api/generated/profile/card/list";
import validateList from "@/api/generated/profile/card/list.validate.js";
import type { CardShowPayload } from "@/api/generated/profile/card/show";
import validateShow from "@/api/generated/profile/card/show.validate.js";
import { at } from "@/api/steps";

export type { CardRow } from "@/api/generated/profile/card/list";
export type { CardShowPayload, ProblemRow };

export const COPY = "/api/profile/card/copy";
export const DELETE = "/api/profile/card/delete";

export function listCards(): Promise<CardListPayload> {
  return getPayload("/api/profile/card/list", validateList);
}

export function getCard(name: string): Promise<CardShowPayload> {
  return getPayload(at("/api/profile/card/show", { name }), validateShow);
}

// The saved file's problems: only the file can say that it is not UTF-8.
export async function checkCard(name: string): Promise<ProblemRow[]> {
  return (await getPayload(at("/api/profile/card/check", { name }), validateCheck)).problems;
}

// Those of a text not saved yet. The card beside them is cut to a length, so nothing is ever rebuilt from it.
export async function problemsOf(text: string): Promise<ProblemRow[]> {
  return (await postJson("/api/profile/card/problems", { text }, validateProblems))!.problems;
}

// `expect`: the fingerprint of the file this replaces; null for a file that must not be there yet.
export async function saveCard(name: string, text: string, expect: string | null): Promise<CardSaved> {
  return (await postJson("/api/profile/card/save", { name, text, expect }, validateSaved))!;
}
