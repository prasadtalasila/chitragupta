import { getPayload, postJson } from "@/api/client";
import validateDeleted from "@/api/generated/draft/actions/delete.validate.js";
import type { ActionRow } from "@/api/generated/draft/actions/list";
import validateList from "@/api/generated/draft/actions/list.validate.js";
import validateSaved from "@/api/generated/draft/actions/save.validate.js";

// Each write answers with the whole list. The click is the person's confirmation: these routes have no confirm step.
export async function listActions(): Promise<ActionRow[]> {
  return (await getPayload("/api/draft/actions/list", validateList)).actions;
}

export async function saveAction(name: string, instruction: string): Promise<ActionRow[]> {
  return (await postJson("/api/draft/actions/save", { name, instruction }, validateSaved))!.actions;
}

// A changed built-in action is restored.
export async function deleteAction(name: string): Promise<ActionRow[]> {
  return (await postJson("/api/draft/actions/delete", { name }, validateDeleted))!.actions;
}
