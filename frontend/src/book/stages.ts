import type { PipelineStop, SpecPipelinePayload } from "@/api/generated/draft/spec/status";

import { STAGE_NAMES, type Stage, STAGES } from "./stageUrl";

export type StopNext = NonNullable<PipelineStop["next"]>;

export interface StageRow {
  id: Stage;
  label: string;
  state: PipelineStop["state"];
  stop: PipelineStop;
}

function stopOf(pipeline: SpecPipelinePayload, id: PipelineStop["id"]): PipelineStop {
  return pipeline.stops.find((found) => found.id === id)!;
}

// The core's five stops as the screen's four stages: the outline is the spec and its sign-off together, and Read stands
// where Sign-off 2 stood. Read records nothing, so its mark follows the Assemble stop: nothing to read until a book is built.
function readState(pipeline: SpecPipelinePayload): PipelineStop["state"] {
  const built = stopOf(pipeline, "assemble").state;
  return built === "assembled" || built === "stale" ? built : "pending";
}

export function stageRows(pipeline: SpecPipelinePayload): StageRow[] {
  const spec = stopOf(pipeline, "spec");
  const signoff = stopOf(pipeline, "signoff_1");
  const outline = spec.state === "problems" ? spec : signoff;
  return STAGES.map((id) => {
    const stop = id === "outline" ? outline : id === "read" ? stopOf(pipeline, "signoff_2") : stopOf(pipeline, id);
    return { id, label: STAGE_NAMES[id], state: id === "read" ? readState(pipeline) : stop.state, stop };
  });
}

// The stage's own line, as the core chose it.
export function stageNext(pipeline: SpecPipelinePayload, stage: Stage): StopNext | null {
  return stageRows(pipeline).find((row) => row.id === stage)!.stop.next;
}

export function currentStage(pipeline: SpecPipelinePayload): Stage {
  if (pipeline.current === "spec" || pipeline.current === "signoff_1") return "outline";
  return pipeline.current === "signoff_2" ? "read" : pipeline.current;
}

// A link written before the Read stage names a core stop; the stops that became stages go where they went.
const OLD_STOPS: Readonly<Record<string, Stage>> = { spec: "outline", signoff_1: "outline", signoff_2: "read" };

export function stageOfStop(stop: string): string {
  return OLD_STOPS[stop] ?? stop;
}
