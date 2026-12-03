import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import NewDraftDialog from "@/landing/NewDraftDialog.vue";
import { GENRES } from "@/landing/genres";
import { BOUND_WAIT } from "@/landing/wait";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { binding, PASSING } from "./draft-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { landingServer } from "./landing-data";
import { button, expectNoNumberedReference, settle, stubLanding, text } from "./landing-dom";

const SURVEY = GENRES[0]!;

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

describe("the new draft dialog", () => {
  async function dialog(plan: Parameters<typeof landingServer>[0] = {}) {
    const fetcher = landingServer(plan);
    const mounted = await mountWithApp(AppShell, {}, "/");
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
    await settle();
    const agent = useAgentStore();
    agent.$patch({ session: { ...SESSION } as never, problem: null });
    (document.querySelector('[data-genre="survey"]') as HTMLButtonElement).click();
    await vi.dynamicImportSettled();
    await settle();
    return { ...mounted, fetcher, agent };
  }

  function field(label: string): HTMLInputElement | HTMLTextAreaElement {
    const found = [...document.querySelectorAll("label")].find((element) => element.textContent?.trim().startsWith(label));
    return found!.querySelector("input, textarea") as HTMLInputElement;
  }

  function type(label: string, value: string): void {
    const box = field(label);
    box.value = value;
    box.dispatchEvent(new Event("input"));
  }

  async function start() {
    button("Start").click();
    await settle();
  }

  function scopes(fetcher: ReturnType<typeof vi.fn>): unknown[] {
    return (fetcher.mock.calls as unknown[][]).filter(([path]) => path === "/api/agent/scope").map(([, init]) => JSON.parse((init as RequestInit).body as string));
  }

  it("suggests a file from the topic until the file is edited, and starts only with both", async () => {
    await dialog();
    expect(button("Start").disabled).toBe(true);
    type("What is it about?", "Twin state sync");
    await settle();
    expect(field("File").value).toBe("content/drafts/twin-state-sync.md");
    type("File", "content/drafts/twins/survey.md");
    type("What is it about?", "Another topic");
    await settle();
    expect(field("File").value).toBe("content/drafts/twins/survey.md");
    expect(button("Start").disabled).toBe(false);
    expect(text()).toContain("A draft that may gain figures is best in its own directory");
  });

  it("binds once, fills the prompt with the request, and sends nothing", async () => {
    const { fetcher, agent } = await dialog();
    const send = vi.spyOn(agent, "send");
    type("What is it about?", "Twin state sync");
    await settle();
    const started = start();
    await flushPromises();
    agent.$patch({ session: { ...SESSION, binding: binding(PASSING, { new: false }) } as never });
    await flushPromises();
    agent.$patch({ session: { ...SESSION, binding: binding("content/drafts/twin-state-sync.md", { new: true }) } as never });
    await started;
    await settle();
    expect(scopes(fetcher)).toEqual([{ tab: agent.tab, draft: "content/drafts/twin-state-sync.md" }]);
    expect(agent.draftText).toBe("Start a Survey in content/drafts/twin-state-sync.md with the survey-writer skill. Topic: Twin state sync.");
    expect(send).not.toHaveBeenCalled();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("says the file exists when the binding is not new, then fills the prompt on request", async () => {
    const { agent } = await dialog();
    agent.$patch({ session: { ...SESSION, binding: binding(PASSING, { new: false }) } as never });
    type("What is it about?", "Staleness");
    type("File", PASSING);
    await settle();
    await start();
    expect(document.querySelector('[role="dialog"] [role="status"]')?.textContent).toBe(`${PASSING} exists already, so the conversation now writes it.`);
    button("Add the request to the prompt").click();
    await settle();
    expect(agent.draftText).toContain(`in ${PASSING} with the survey-writer skill`);
  });

  it("fills the prompt when no session event names the binding in time", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const { agent } = await dialog();
    type("What is it about?", "Twin");
    await settle();
    button("Start").click();
    await flushPromises();
    vi.advanceTimersByTime(BOUND_WAIT);
    vi.useRealTimers();
    await settle();
    expect(agent.draftText).toContain("content/drafts/twin.md");
  });

  it.each([
    [422, "content/drafts/x.txt is not a draft: a draft ends in .md or .tex."],
    [409, "This draft is open for writing in another tab"],
  ])("keeps the dialog open with the server's %i words under the field", async (status, words) => {
    const { fetcher, agent } = await dialog({ scope: { status, body: { detail: words } } });
    type("What is it about?", "Twin");
    await settle();
    await start();
    expect(scopes(fetcher)).toHaveLength(1);
    expect(document.getElementById("new-draft-problem")?.textContent).toBe(words);
    expect(field("File").getAttribute("aria-describedby")).toContain("new-draft-problem");
    expect(agent.draftText).toBe("");
    expectNoNumberedReference();
  });

  it("starts empty each time it opens", async () => {
    await dialog({ scope: { status: 409, body: { detail: "This draft is open for writing in another tab" } } });
    type("What is it about?", "Twin");
    await settle();
    await start();
    button("Close").click();
    await settle();
    (document.querySelector('[data-genre="survey"]') as HTMLButtonElement).click();
    await vi.dynamicImportSettled();
    await settle();
    expect([field("What is it about?").value, field("File").value]).toEqual(["", ""]);
    expect(document.getElementById("new-draft-problem")?.textContent).toBe("");
  });

  it("stays closed until asked", async () => {
    await mountWithApp({ render: () => h(NewDraftDialog, { open: false, genre: SURVEY }) });
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });
});

