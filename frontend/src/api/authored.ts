import { postJson, Refusal } from "@/api/client";
import { validatorFor } from "@/api/commands";
import type { AuthoredResult } from "@/api/generated/api/authored";
import validateAuthored from "@/api/generated/api/authored.validate.js";
import type { ConfirmPayload } from "@/api/generated/api/confirm";
import validateConfirm from "@/api/generated/api/confirm.validate.js";
import { without } from "@/api/outputs";
import { writeView } from "@/commands/specs";

export type Body = Record<string, unknown>;

export async function askConfirm(route: string, body: Body): Promise<ConfirmPayload> {
  return (await postJson("/api/confirm", { route, body }, validateConfirm))!;
}

// A route with no form on the Commands screen, by the leaf whose schema its payload follows.
const UNLISTED: Record<string, string> = { "/api/draft/tldr/write": "draft tldr write" };

// The wrapper is checked by its own schema, the payload inside it by its leaf's.
export async function postAuthored(route: string, body: Body, expect: string): Promise<AuthoredResult> {
  const answer = (await postJson(route, { ...body, expect }, validateAuthored))!;
  const view = UNLISTED[route] ? { leaf: UNLISTED[route], unprinted: [] } : writeView(route);
  const validate = without(await validatorFor(view.leaf), view.unprinted);
  if (!validate(answer.payload)) throw new Refusal("shape", validate.errors?.[0]?.instancePath || "/");
  return answer;
}
