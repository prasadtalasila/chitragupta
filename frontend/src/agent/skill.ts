import { useAgentStore } from "@/stores/agent";

// OpenCode's copies of the skills end in "-opencode", so a request there names that one.
export function skillFor(skill: string): string {
  return useAgentStore().session?.harness === "opencode" ? `${skill}-opencode` : skill;
}
