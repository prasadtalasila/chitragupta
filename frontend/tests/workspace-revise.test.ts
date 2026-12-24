import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { useAgentStore } from "@/stores/agent";
import DraftToolbar from "@/workspace/DraftToolbar.vue";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle as landed } from "./landing-dom";
import { DRAFT, stepsEntry } from "./steps-data";

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(unmountAll);

const revise = () => document.querySelector<HTMLButtonElement>("[data-revise]");

async function toolbar(entry: Partial<StepsEntry> | null, props: object = {}, harness = "claude") {
  await mountWithApp(DraftToolbar, { draft: DRAFT, mode: "read", fits: true, entry: entry && stepsEntry(entry), ...props });
  useAgentStore().$patch({ session: { ...SESSION, harness: harness as never } });
  await settle();
}

async function form(words: string) {
  revise()!.click();
  await vi.waitFor(() => expect(document.querySelector("[data-revise-words]")).not.toBeNull());
  const box = document.querySelector<HTMLTextAreaElement>("[data-revise-words]")!;
  box.value = words;
  box.dispatchEvent(new Event("input"));
  await settle();
}

function drafted(state: "done" | "pending"): Partial<StepsEntry> {
  const { stages } = stepsEntry();
  return { stage: null, stages: stages.map((stage) => (stage.id === "draft" ? { ...stage, tasks: [{ ...stage.tasks[0]!, state }] } : stage)) };
}

describe("Revise…", () => {
  it("is offered once the draft is prose, and on one from before stages once it has headings", async () => {
    const offered: unknown[] = [];
    for (const entry of [null, { stage: "skeleton" }, { stage: "draft" }, { stage: "revised" }, drafted("pending"), drafted("done")] as const) {
      await toolbar(entry);
      offered.push(revise() !== null);
      unmountAll();
    }
    expect(offered).toEqual([false, false, true, true, false, true]);
  });

  it("asks draft-reviser for what the change needs, and sends nothing", async () => {
    await toolbar({ stage: "draft" });
    await form("  ");
    expect(document.querySelector<HTMLButtonElement>("[data-revise-add]")!.disabled).toBe(true);
    unmountAll();
    await toolbar({ stage: "draft" });
    await form(" Shorten section 2. ");
    expect(document.querySelector("[data-revise-form]")!.textContent).toContain("costs much more");
    document.querySelector<HTMLElement>("[data-revise-add]")!.click();
    await landed();
    expect(useAgentStore().draftText).toBe(`Revise ${DRAFT} with the draft-reviser skill.\nChange: Shorten section 2.`);
    expect(document.querySelector("[data-revise-form]")).toBeNull();
  });

  it("asks corpus-reviser for the whole corpus, by OpenCode's name for it there", async () => {
    await toolbar({ stage: "revised" }, {}, "opencode");
    await form("Widen it.");
    document.querySelector<HTMLInputElement>('input[value="corpus-reviser"]')!.click();
    await settle();
    document.querySelector<HTMLElement>("[data-revise-add]")!.click();
    await landed();
    expect(useAgentStore().draftText).toBe(`Revise ${DRAFT} with the corpus-reviser-opencode skill. Re-check the entire draft against the whole corpus.\nChange: Widen it.`);
  });

  it("waits for a save while the open text has unsaved edits", async () => {
    await toolbar({ stage: "draft" }, { dirty: true });
    expect([revise()!.disabled, revise()!.title]).toEqual([true, "Save first: the agent reads the saved file"]);
  });
});
