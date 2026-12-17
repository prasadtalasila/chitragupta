import type { PipelineStop, SpecPipelinePayload } from "@/api/generated/draft/spec/status";

import { STAGE_NAMES, type Stage, STAGES } from "./stageUrl";

export interface StageRow {
  id: Stage;
  label: string;
  state: PipelineStop["state"];
  stop: PipelineStop;
}

function stopOf(pipeline: SpecPipelinePayload, id: PipelineStop["id"]): PipelineStop {
  return pipeline.stops.find((found) => found.id === id)!;
}

// The core's five stops as the screen's stages: the outline is the spec and its sign-off together. Sign-off 2 records
// nothing and has no row until the Read stage has a page.
export function stageRows(pipeline: SpecPipelinePayload): StageRow[] {
  const spec = stopOf(pipeline, "spec");
  const signoff = stopOf(pipeline, "signoff_1");
  const outline = spec.state === "problems" ? spec : signoff;
  return STAGES.map((id) => {
    const stop = id === "outline" ? outline : stopOf(pipeline, id);
    return { id, label: STAGE_NAMES[id], state: stop.state, stop };
  });
}

export function currentStage(pipeline: SpecPipelinePayload): Stage {
  if (pipeline.current === "spec" || pipeline.current === "signoff_1") return "outline";
  return pipeline.current === "signoff_2" ? "assemble" : pipeline.current;
}
