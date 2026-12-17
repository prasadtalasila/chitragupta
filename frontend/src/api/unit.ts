import { getPayload } from "@/api/client";
import type { UnitContractPayload } from "@/api/generated/draft/unit/contract";
import validateContract from "@/api/generated/draft/unit/contract.validate.js";
import { at } from "@/api/steps";

export function unitContract(book: string, unit: string): Promise<UnitContractPayload> {
  return getPayload(at("/api/draft/unit/contract", { book, unit }), validateContract);
}
