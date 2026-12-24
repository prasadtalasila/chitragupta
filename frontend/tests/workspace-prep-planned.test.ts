import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";
import PrepStrip from "@/workspace/PrepStrip.vue";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

const DRAFT = "content/drafts/fresh/notes.md";
const FILES: Record<string, string> = { "scope.md": "# Scope\n\n- genre: survey\n", "steering.md": "- Topic: battery twins\n" };

async function handed(planned: boolean, text: string, harness: "claude" | "opencode" = "claude"): Promise<string> {
  vi.stubGlobal("fetch", vi.fn((path: string) => {
    const url = new URL(path, "http://x");
    const name = url.searchParams.get("name");
    if (url.pathname === "/api/draft/text") return answer({ draft: DRAFT, text, expect: "e".repeat(64) });
    if (name) return answer({ draft: DRAFT, name, text: FILES[name], expect: "e".repeat(64), editable: true });
    return answer({ scope: "draft" });
  }));
  await mountWithApp(PrepStrip, { draft: DRAFT, titleOnly: !planned, bound: false, planned, marks: { scope: "empty", outline: "empty", evidence: "empty" } });
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION, harness } });
  await settle();
  document.querySelector<HTMLElement>("[data-prep-hand]")!.click();
  await settle();
  return agent.draftText;
}

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(unmountAll);

it("asks for the skeleton of a planned draft, whatever headings it holds", async () => {
  expect(await handed(true, "# Notes\n\n## One\n")).toBe(`Write the skeleton of a Survey in ${DRAFT} with the skeleton-writer skill. Topic: battery twins.`);
});

it.each([[true, "skeleton-writer-opencode"], [false, "survey-writer-opencode"]] as const)("names OpenCode's own copy of the skill (planned: %s)", async (planned, skill) => {
  expect(await handed(planned, "# Notes\n", "opencode")).toContain(`with the ${skill} skill.`);
});
