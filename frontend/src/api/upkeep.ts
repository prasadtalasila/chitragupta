import { getPayload } from "@/api/client";
import type { DossierUpkeepPayload } from "@/api/generated/draft/dossier/upkeep";
import validateUpkeep from "@/api/generated/draft/dossier/upkeep.validate.js";
import { at } from "@/api/steps";

// Every job's state, or with `job` that one's in full: the corpus's then runs the draft's searches.
export function getUpkeep(draft: string, job?: string): Promise<DossierUpkeepPayload> {
  return getPayload(at("/api/draft/dossier/upkeep", job ? { draft, job } : { draft }), validateUpkeep);
}
