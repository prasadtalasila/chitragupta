import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import type { stubResizeObserver } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./skeleton-data";
import { stepsAnswer, stepsEntry, type StepsPlan } from "./steps-data";
import { stepsAt } from "./steps-dom";

export const REQUEST = `Expand the skeleton in ${DRAFT} to a full draft with the skeleton-expander skill.`;
export const expand = () => document.querySelector<HTMLButtonElement>("[data-expand]")!;
let observer: ReturnType<typeof stubResizeObserver>;

export function setUp(): void {
  observer = stubLanding();
}

export async function at(entry: Partial<StepsEntry>, step = "skeleton", plan: StepsPlan = {}) {
  const mounted = await stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry(entry)), ...plan }, `?step=${step}`);
  useAgentStore().$patch({ session: { ...SESSION } });
  await settle();
  return mounted;
}
