import type { ApprovalAnswered } from "@/api/generated/api/agent-approval";
import validateApproval from "@/api/generated/api/agent-approval.validate.js";
import type { PromptAccepted } from "@/api/generated/api/agent-prompt";
import validatePrompt from "@/api/generated/api/agent-prompt.validate.js";
import type { RolledBack } from "@/api/generated/api/agent-rollback";
import validateRollback from "@/api/generated/api/agent-rollback.validate.js";
import type { ScopeChosen } from "@/api/generated/api/agent-scope";
import validateScope from "@/api/generated/api/agent-scope.validate.js";
import type { AgentEvent, ApprovalEvent } from "@/api/generated/webapp/agent-event";
import validateEvent from "@/api/generated/webapp/agent-event.validate.js";
import type { Choice } from "@/agent/modelChoice";
import type { SseMessage } from "@/lib/sse";

import { openStream, postJson, Refusal } from "./client";

export type EventReader = (onEvent: (event: AgentEvent) => void) => Promise<void>;

function eventOf(message: SseMessage): AgentEvent {
  let doc: unknown;
  try {
    doc = JSON.parse(message.data);
  } catch {
    throw new Refusal("shape", "/");
  }
  if (!validateEvent(doc)) throw new Refusal("shape", validateEvent.errors?.[0]?.instancePath || "/");
  return doc;
}

export async function openSession(tab: string, resume: string | null, signal: AbortSignal, after = 0): Promise<EventReader> {
  const body = { tab, ...(resume && { resume }), ...(after > 0 && { after }) };
  const read = await openStream("/api/agent/session", body, signal);
  return (onEvent) => read((message) => onEvent(eventOf(message)));
}

export async function sendPrompt(tab: string, text: string, { model, effort }: Choice): Promise<PromptAccepted> {
  const body = { tab, text, ...(model && { model }), ...(effort && { effort }) };
  return (await postJson("/api/agent/prompt", body, validatePrompt)) as PromptAccepted;
}

export async function interrupt(tab: string): Promise<void> {
  await postJson("/api/agent/interrupt", { tab });
}

export async function cancelReading(tab: string, id: string): Promise<void> {
  await postJson("/api/agent/reading/cancel", { tab, id });
}

export async function startNew(tab: string): Promise<void> {
  await postJson("/api/agent/new", { tab });
}

export async function answerApproval(
  tab: string,
  request: string,
  answer: ApprovalEvent["answers"][number],
): Promise<ApprovalAnswered> {
  return (await postJson("/api/agent/approval", { tab, request, answer }, validateApproval)) as ApprovalAnswered;
}

// `null` returns the conversation to reading only.
export async function chooseScope(tab: string, draft: string | null): Promise<ScopeChosen> {
  return (await postJson("/api/agent/scope", { tab, draft }, validateScope)) as ScopeChosen;
}

export async function rollBack(tab: string): Promise<RolledBack> {
  return (await postJson("/api/agent/rollback", { tab }, validateRollback)) as RolledBack;
}
