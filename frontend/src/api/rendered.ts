import { getPayload } from "@/api/client";
import type { RenderedFiles } from "@/api/generated/api/rendered-files";
import validateFiles from "@/api/generated/api/rendered-files.validate.js";
import { at } from "@/api/steps";

export function getRendered(draft: string): Promise<RenderedFiles> {
  return getPayload(at("/api/draft/rendered", { draft }), validateFiles);
}
