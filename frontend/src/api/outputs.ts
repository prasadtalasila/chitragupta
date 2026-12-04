import { getBlob, postJson, type Validator } from "@/api/client";
import { type Payload, validatorFor } from "@/api/commands";
import type { WriteView } from "@/commands/specs";

// The route returns the builder's whole payload: the keys `--json` does not print yet are checked apart from the schema.
export function without(validate: Validator<Payload>, unprinted: readonly string[]): Validator<Payload> {
  const check = ((doc: unknown): doc is Payload => {
    const shown = doc !== null && typeof doc === "object" ? Object.fromEntries(Object.entries(doc).filter(([key]) => !unprinted.includes(key))) : doc;
    const valid = validate(shown);
    check.errors = validate.errors;
    return valid;
  }) as Validator<Payload>;
  return check;
}

export async function postWrite(view: WriteView, body: Record<string, unknown>): Promise<Payload> {
  const validate = without(await validatorFor(view.leaf), view.unprinted);
  return (await postJson(view.path, body, validate))!;
}

export function getOutput(path: string): Promise<Blob> {
  return getBlob(`/api/output?${new URLSearchParams({ path })}`);
}
