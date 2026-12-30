import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSections } from "@/api/feedback";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { settle } from "./landing-dom";
import { prompt, setUpReader } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, click, opened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), moveFindings: vi.fn(), markKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));

const form = () => document.querySelector<HTMLElement>("[data-read-as-form]")!;
const ask = () => click(document.querySelector<HTMLElement>("[data-read-as]")!);
const session = (fields: object) => useAgentStore().$patch({ session: { ...SESSION, binding: { draft: DRAFT }, ...fields } as never });

describe("Read as… and who writes the draft", () => {
  beforeEach(() => {
    setUpReader();
    vi.mocked(getSections).mockResolvedValue({ sections: [] } as never);
  });
  afterEach(tearDown);

  it("fills the prompt and hands nothing over while the agent only reads", async () => {
    await opened();
    session({ binding: null });
    const claim = vi.spyOn(useAgentStore(), "claim");
    await ask();
    expect(text(form().querySelector("[data-read-as-how]"))).toBe("A separate agent reads. It changes no text, and you can keep editing meanwhile.");
    expect(text(form())).not.toMatch(/hand|take back/i);
    await click(button(form(), "Add to prompt"));
    expect(prompt()).toBe(["Read this draft as the reader on a card with the reader-read-through skill.", `Draft: ${DRAFT}`, "Card: mine", "Part: the whole draft"].join("\n"));
    expect([claim.mock.calls.length, form()]).toEqual([0, null]);
  });

  it("promises no editing of a draft the agent holds, and leaves it held", async () => {
    await opened();
    await ask();
    session({});
    await settle();
    expect(text(form().querySelector("[data-read-as-how]"))).toBe("A separate agent reads. It changes no text.");
    expect(button(form(), "Add to prompt").disabled).toBe(false);
  });

  it("is off while the agent writes another draft, for which alone it saves", async () => {
    await opened();
    session({ binding: { draft: "content/drafts/other.md" } });
    await ask();
    expect(text(form().querySelector("[data-read-as-other]"))).toBe("The agent is writing another draft, content/drafts/other.md, and saves what it finds for that one alone. Take that draft back first.");
    expect(button(form(), "Add to prompt").disabled).toBe(true);
    session({ binding: null });
    await settle();
    expect([form().querySelector("[data-read-as-other]"), button(form(), "Add to prompt").disabled]).toEqual([null, false]);
  });
});
