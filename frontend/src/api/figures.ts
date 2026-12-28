import { getPayload } from "@/api/client";
import type { FigureListPayload } from "@/api/generated/figure/list";
import validateList from "@/api/generated/figure/list.validate.js";
import { at } from "@/api/steps";

export function getFigures(draft: string): Promise<FigureListPayload> {
  return getPayload(at("/api/figure/list", { draft }), validateList);
}
