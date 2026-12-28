import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import RollbackDialog from "@/shell/RollbackDialog.vue";
import { useAgentStore } from "@/stores/agent";
import PrepStrip from "@/workspace/PrepStrip.vue";
import ConfirmBind from "@/steps/ConfirmBind.vue";
import AskToRead from "@/style/AskToRead.vue";
import AgentPane from "@/panes/AgentPane.vue";
import FeedbackAsk from "@/cards/feedback/FeedbackAsk.vue";
import DraftToolbar from "@/workspace/DraftToolbar.vue";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { binding, buttonNamed, PASSING, posted, served } from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { reasonOf } from "./reasons-dom";
import { sizeTools } from "./toolbar-dom";

const THERE = "This conversation is open in another tab.";

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function shows(component: object, props: Record<string, unknown>, superseded = true) {
  const fetcher = served();
  await mountWithApp(component, props);
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION, binding: binding(PASSING) }, superseded });
  await settle();
  return { agent, fetcher };
}

const toolbar = { draft: PASSING, mode: "read", fits: true, entry: null };
const strip = { draft: PASSING, titleOnly: true, bound: false, marks: { scope: "empty", outline: "empty", evidence: "empty" } };

describe("a tab whose conversation another tab took over", () => {
  it.each([
    ["the toolbar", DraftToolbar, toolbar],
    ["the strip of an unwritten draft", PrepStrip, strip],
    ["the Style page", AskToRead, { draft: PASSING, needed: true, waits: null }],
  ])("says why Hand to agent is off on %s", async (_, component, props) => {
    await shows(component, props);
    const hand = buttonNamed("Hand to agent");
    expect([hand.disabled, reasonOf(hand)]).toEqual([true, THERE]);
    expect(document.body.textContent).not.toContain("hand it the draft first");
  });

  it("says it in the toolbar's menu, where the button is there", async () => {
    sizeTools(0);
    await shows(DraftToolbar, { ...toolbar, fits: false });
    document.querySelector<HTMLElement>("[data-more]")!.click();
    await settle();
    expect(document.querySelector("[data-more-item=hand]")).not.toBeNull();
    expect(document.querySelector("#more-hand")!.textContent).toBe(THERE);
  });

  it("hands nothing over from Home's dialog, and says why there", async () => {
    const { agent, fetcher } = await shows(ConfirmBind, { open: true, draft: PASSING, title: "Staleness" });
    const button = buttonNamed("Agent");
    expect([button.disabled, reasonOf(button)]).toEqual([true, THERE]);
    button.click();
    await settle();
    expect(posted(fetcher, "/api/agent/scope")).toEqual([]);
    agent.$patch({ session: null, superseded: false });
    await settle();
    expect([button.disabled, reasonOf(button)]).toEqual([true, "The agent is not connected."]);
    agent.$patch({ session: { ...SESSION } });
    await settle();
    expect([button.disabled, reasonOf(button)]).toEqual([false, null]);
  });

  it("no longer names a draft the agent writes, nor rolls it back", async () => {
    await shows(AgentPane, {});
    expect(document.body.textContent).toContain(THERE);
    expect(document.querySelector("[data-agent-grant]")).toBeNull();
    unmountAll();
    await shows(RollbackDialog, { open: true });
    expect(document.querySelector("#rollback-blocked")!.textContent).toBe("No draft is bound now.");
  });

  it.each([true, false])("counts the draft as handed in Feedback only while it follows the conversation: superseded %s", async (superseded) => {
    await shows(FeedbackAsk, { draft: PASSING, dirty: false, cursor: () => 1 }, superseded);
    document.querySelector<HTMLElement>("[data-feedback]")!.click();
    await settle();
    expect(document.querySelector("[data-feedback-twice]") !== null).toBe(superseded);
  });
});
