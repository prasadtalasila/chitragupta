import type { ApprovalEvent } from "@/api/generated/webapp/agent-event";

import type { Answer } from "./reduce";

const ORDER: readonly Answer[] = ["once", "draft", "conversation", "deny"];

export const LABELS: Readonly<Record<Answer, string>> = {
  once: "Once",
  draft: "For this draft",
  conversation: "For this conversation",
  deny: "Deny",
};

export function headingOf(card: ApprovalEvent): string {
  return card.reason === "sign_off" ? "Sign-off" : "Allow this command?";
}

// Only what the event lists, so a sign-off offers Once and Deny; the route refuses any other.
export function answersOf(card: ApprovalEvent): Answer[] {
  return ORDER.filter((answer) => card.answers.includes(answer));
}

// For this draft names the path it binds, so a screen reader hears what the click widens.
export function nameOf(card: ApprovalEvent, answer: Answer): string | undefined {
  return answer === "draft" ? `For this draft: ${card.bind}` : undefined;
}

export function announcementOf(card: ApprovalEvent | undefined): string {
  if (!card) return "";
  const heading = headingOf(card);
  return `The agent is waiting for your answer: ${heading}${heading.endsWith("?") ? "" : "."} Press Ctrl+Shift+3 to answer.`;
}
