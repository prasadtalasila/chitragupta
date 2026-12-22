import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { labelOf, mismatchOf, withModel } from "@/agent/modelChoice";
import { CHOICE_KEY, savedChoice } from "@/agent/tab";
import type { ModelsEvent } from "@/api/generated/webapp/agent-event";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import { button, pane, paneText, settle as settleDom } from "./agent-dom";
import { attached, server, SESSION, settle, withToken } from "./agent-server";
import { stubResizeObserver, unmountAll } from "./helpers";

const NONE = { model: null, effort: null };
const A_HIGH = { model: "a", effort: "high" };

function models(fields: Partial<ModelsEvent> = {}): ModelsEvent {
  return {
    kind: "models",
    seq: 2,
    agent: null,
    options: [
      { id: "default", name: "Default", resolved: "model-a-1", efforts: ["low"] },
      { id: "a", name: "Model A", resolved: "model-a-1", efforts: ["low", "high"] },
      { id: "b", name: "Model B", resolved: null, efforts: [] },
      { id: "c[1m]", name: "Model C", resolved: null, efforts: ["low"] },
    ],
    choice: NONE,
    fixed: false,
    running: null,
    ...fields,
  };
}

function control(): HTMLButtonElement {
  return document.querySelector("[data-model-control]") as HTMLButtonElement;
}

function select(name: "model" | "effort"): HTMLSelectElement | null {
  return document.querySelector(`select[data-${name}]`);
}

async function set(name: "model" | "effort", value: string) {
  const found = select(name)!;
  found.value = value;
  found.dispatchEvent(new Event("change"));
  await settleDom();
}

async function opened(state: Record<string, unknown>) {
  const mounted = await pane(state);
  control().click();
  await settleDom();
  return mounted;
}

beforeEach(() => {
  stubResizeObserver();
  sessionStorage.clear();
  HTMLElement.prototype.scrollTo = vi.fn() as never;
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }));
});

describe("naming the model and effort", () => {
  it.each([
    [models(), NONE, "Agent's own setting"],
    [models(), A_HIGH, "Model A · high"],
    [models(), { model: "gone", effort: null }, "gone"],
    [models({ running: "model-a-1" }), NONE, "Agent's own setting"],
    [models({ fixed: true, running: "model-a-1" }), NONE, "Model A"],
    [models({ fixed: true, running: "other" }), NONE, "other"],
    [models({ fixed: true, running: "model-a-1", choice: A_HIGH }), A_HIGH, "Model A · high"],
    [models({ fixed: true, running: "b", choice: A_HIGH }), A_HIGH, "Model B · high"],
  ])("says what runs (%#)", (event, choice, label) => {
    expect(labelOf(event, choice)).toBe(label);
  });

  it.each([
    [null, null],
    [models({ running: "b" }), null],
    [models({ choice: A_HIGH }), null],
    [models({ choice: A_HIGH, running: "model-a-1" }), null],
    [models({ choice: { model: "c[1m]", effort: null }, running: "c" }), null],
    [models({ choice: A_HIGH, running: "b" }), { chosen: "Model A", running: "Model B" }],
  ])("tells a mismatch only between a chosen model and another one running (%#)", (event, found) => {
    expect(mismatchOf(event)).toEqual(found);
  });

  it("keeps an effort the new model has and drops one it lacks", () => {
    const { options } = models();
    expect(withModel(options, { model: "a", effort: "low" }, "c[1m]")).toEqual({ model: "c[1m]", effort: "low" });
    expect(withModel(options, A_HIGH, "c[1m]")).toEqual({ model: "c[1m]", effort: null });
    expect(withModel(options, A_HIGH, null)).toEqual(NONE);
  });
});

describe("the control beside Send", () => {
  afterEach(unmountAll);

  it("is absent, and the hint shows, when the agent offers no models", async () => {
    await pane();
    expect(control()).toBeNull();
    expect(document.getElementById("agent-prompt-hint")?.className).not.toContain("sr-only");
  });

  it("starts at the agent's own setting, with no effort to choose", async () => {
    await opened({ models: models() });
    expect(control().textContent).toBe("Model and effort: Agent's own setting");
    expect([...select("model")!.options].map((option) => option.text)).toEqual(["Agent's own setting", "Default", "Model A", "Model B", "Model C"]);
    expect(select("effort")).toBeNull();
  });

  it("offers the chosen model's levels, and hides Effort for a model with none", async () => {
    const { agent } = await opened({ models: models() });
    await set("model", "a");
    expect([...select("effort")!.options].map((option) => option.text)).toEqual(["Agent's own setting", "low", "high"]);
    await set("effort", "high");
    expect(agent.choice).toEqual(A_HIGH);
    expect(control().textContent).toBe("Model and effort: Model A · high");
    await set("model", "b");
    expect(agent.choice).toEqual({ model: "b", effort: null });
    expect(select("effort")).toBeNull();
    await set("model", "");
    expect(agent.choice).toEqual(NONE);
  });

  it("is fixed once the conversation began, and leads to a new one", async () => {
    await opened({ models: models({ fixed: true, choice: A_HIGH }), choice: A_HIGH });
    expect(select("model")).toBeNull();
    expect(document.body.textContent).toContain("To change these, start a new conversation.");
    button("New conversation…").click();
    await settleDom();
    expect(useShellStore().newConversationOpen).toBe(true);
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain("Start a new conversation?");
  });

  it("says when the agent runs another model than the one chosen", async () => {
    const items = [{ key: 1, agent: null, kind: "text", text: "hi", open: false }];
    const { agent } = await pane({ items, models: models({ fixed: true, choice: A_HIGH, running: "b" }), choice: A_HIGH });
    expect(paneText()).toContain("You chose Model A. The agent is using Model B.");
    agent.$patch({ models: models({ fixed: true, choice: A_HIGH, running: "model-a-1" }) });
    await settleDom();
    expect(document.querySelector("[data-model-mismatch]")).toBeNull();
  });
});

describe("keeping and sending the choice", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    withToken();
  });

  afterEach(() => useAgentStore().detach());

  async function say(agent: ReturnType<typeof useAgentStore>, text: string) {
    agent.draftText = text;
    await agent.send();
  }

  it("sends the choice with every prompt, and after a new conversation", async () => {
    const { fake, agent } = await attached();
    agent.pick(A_HIGH);
    await say(agent, "one");
    await say(agent, "two");
    await agent.startNew();
    await say(agent, "three");
    const tab = agent.tab;
    expect(fake.bodies["/api/agent/prompt"]).toEqual(["one", "two", "three"].map((text) => ({ tab, text, ...A_HIGH })));
  });

  it("sends a model alone when no effort is chosen", async () => {
    const { fake, agent } = await attached();
    agent.pick({ model: "b", effort: null });
    await say(agent, "one");
    expect(fake.bodies["/api/agent/prompt"]).toEqual([{ tab: agent.tab, text: "one", model: "b" }]);
  });

  it("restores the choice after a reload", async () => {
    useAgentStore().pick(A_HIGH);
    setActivePinia(createPinia());
    expect(useAgentStore().choice).toEqual(A_HIGH);
  });

  it.each(["{", "3", '{"model":4,"effort":"high"}', '{"effort":"high"}'])("ignores a saved choice it cannot read: %s", (saved) => {
    sessionStorage.setItem(CHOICE_KEY, saved);
    expect(savedChoice(window)).toEqual(NONE);
  });

  it("takes the server's choice once it is fixed, and leaves its own before that", async () => {
    const { fake, agent } = await attached();
    agent.pick({ model: "b", effort: null });
    fake.latest().push(models());
    await settle();
    expect(agent.choice.model).toBe("b");
    fake.latest().push(models({ seq: 3, fixed: true, choice: A_HIGH }));
    await settle();
    expect(agent.choice).toEqual(A_HIGH);
  });

  it("drops a choice the server refuses, says so, and keeps the text to send again", async () => {
    const { fake, agent } = await attached();
    agent.pick(A_HIGH);
    fake.plan("/api/agent/prompt", { status: 422, body: { detail: "the agent does not offer that model or effort" } });
    await say(agent, "one");
    expect(agent.notice).toBe("the agent does not offer that model or effort. Send again to use the agent's own setting.");
    expect(agent.choice).toEqual(NONE);
    expect(agent.draftText).toBe("one");
    await agent.send();
    expect(fake.bodies["/api/agent/prompt"]?.at(-1)).toEqual({ tab: agent.tab, text: "one" });
  });

  it("keeps the choice when a prompt fails for another reason", async () => {
    const { fake, agent } = await attached();
    agent.pick(A_HIGH);
    fake.plan("/api/agent/prompt", { status: 409, body: { detail: "busy" } });
    await say(agent, "one");
    expect([agent.notice, agent.choice]).toEqual(["busy", A_HIGH]);
  });

  it("forgets the old list when the tab starts over", async () => {
    server();
    const agent = useAgentStore();
    agent.$patch({ session: { ...SESSION } as never, models: models() });
    await agent.takeOver();
    expect(agent.models).toBeNull();
  });
});
