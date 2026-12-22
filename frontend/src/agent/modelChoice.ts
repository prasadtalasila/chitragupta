import type { ModelsEvent } from "@/api/generated/webapp/agent-event";

export type Choice = ModelsEvent["choice"];
export type ModelOption = ModelsEvent["options"][number];

export const OWN = "Agent's own setting";
export const NO_CHOICE: Readonly<Choice> = { model: null, effort: null };

// Claude Code marks a longer context window as `[1m]` on a model's id, and leaves it off the model it reports.
function plain(model: string): string {
  return model.replace(/\[[^\]]*\]$/, "");
}

function runsAs(option: ModelOption): string {
  return plain(option.resolved ?? option.id);
}

export function optionOf(options: ModelOption[], id: string | null): ModelOption | undefined {
  return options.find((option) => option.id === id);
}

// The last match: Claude Code lists its default first, then the same model by name.
function nameOf(options: ModelOption[], running: string): string {
  return options.findLast((option) => runsAs(option) === plain(running))?.name ?? running;
}

export interface Mismatch {
  chosen: string;
  running: string;
}

export function mismatchOf(models: ModelsEvent | null): Mismatch | null {
  const option = models && optionOf(models.options, models.choice.model);
  if (!option || !models.running || runsAs(option) === plain(models.running)) return null;
  return { chosen: option.name, running: nameOf(models.options, models.running) };
}

export function labelOf(models: ModelsEvent, choice: Choice): string {
  const chosen = optionOf(models.options, choice.model)?.name ?? choice.model;
  const running = models.fixed && models.running && (choice.model === null || mismatchOf(models)) ? nameOf(models.options, models.running) : null;
  return [running ?? chosen ?? OWN, choice.effort].filter(Boolean).join(" · ");
}

// A level the new model lacks would be refused, so it goes back to the agent's own.
export function withModel(options: ModelOption[], choice: Choice, model: string | null): Choice {
  const efforts = optionOf(options, model)?.efforts ?? [];
  return { model, effort: choice.effort !== null && efforts.includes(choice.effort) ? choice.effort : null };
}
