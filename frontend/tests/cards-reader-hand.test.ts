import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { saveDossierFile } from "@/api/dossierFile";
import { getSections } from "@/api/feedback";
import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { settle } from "./landing-dom";
import { prompt, refused, setUpReader } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, click, opened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), moveFindings: vi.fn(), markKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/dossierFile", () => ({ getDossierFile: vi.fn(), saveDossierFile: vi.fn(async () => ({})) }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));

const form = () => document.querySelector<HTMLElement>("[data-read-as-form]")!;
const ask = () => click(document.querySelector<HTMLElement>("[data-read-as]")!);
const session = (fields: object) => useAgentStore().$patch({ session: { ...SESSION, binding: { draft: DRAFT }, ...fields } as never });

describe("Read as… while the agent may not write the draft, and so would file nothing", () => {
  const HAND = "Hand over and add to prompt";
  beforeEach(() => {
    setUpReader();
    vi.mocked(getSections).mockResolvedValue({ sections: [] } as never);
  });
  afterEach(tearDown);

  it("says so, and hands the draft over before it fills the prompt", async () => {
    await opened();
    session({ binding: null });
    const claim = vi.spyOn(useAgentStore(), "claim").mockImplementation(async () => (session({}), null));
    await ask();
    expect(text(form().querySelector("[data-read-as-hand]"))).toBe("The agent reads as this reader and leaves the text as it is. To file what it finds it must hold the draft, so this hands it over: you cannot edit the draft until you take it back, with the Take back button under the toolbar of Draft › Content.");
    expect(prompt()).toBe("");
    await click(button(form(), HAND));
    await vi.waitFor(() => expect(prompt()).toBe(["Read this draft as the reader on a card with the reader-read-through skill.", `Draft: ${DRAFT}`, "Card: mine", "Part: the whole draft"].join("\n")));
    expect([claim.mock.calls, form()]).toEqual([[[DRAFT]], null]);
  });

  it("asks first when the agent writes another draft, and adds nothing if that is refused", async () => {
    await opened();
    session({ binding: { draft: "content/drafts/other.md" } });
    const claim = vi.spyOn(useAgentStore(), "claim").mockResolvedValueOnce(refused("Another turn runs.")).mockResolvedValue(null);
    await ask();
    await click(button(form(), HAND));
    expect(claim).not.toHaveBeenCalled();
    await click(document.querySelector<HTMLElement>("[data-move-grant]")!);
    expect([claim.mock.calls.length, prompt()]).toEqual([1, ""]);
    expect(text(form().querySelector("[role=alert]"))).toContain("could not send that");
  });

  it("asks to save the dossier's unsaved files first, and hands nothing over when that is closed", async () => {
    await opened();
    session({ binding: null });
    const claim = vi.spyOn(useAgentStore(), "claim").mockResolvedValue(null);
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await ask();
    await click(button(form(), HAND));
    await vi.waitFor(() => expect(text(document.querySelector("[data-unsaved-file]"))).toBe("scope.md"));
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect([document.querySelector("[data-unsaved-file]"), claim.mock.calls.length, prompt()]).toEqual([null, 0, ""]);
  });

  it("hands the draft over and fills the prompt once they are saved", async () => {
    await opened();
    session({ binding: null });
    vi.spyOn(useAgentStore(), "claim").mockImplementation(async () => (session({}), null));
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await ask();
    await click(button(form(), HAND));
    await vi.waitFor(() => expect(document.querySelector("[data-save-hand]")).not.toBeNull());
    await click(document.querySelector<HTMLElement>("[data-save-hand]")!);
    await vi.waitFor(() => expect(prompt()).toContain("Card: mine"));
    expect(vi.mocked(saveDossierFile).mock.calls).toEqual([[DRAFT, "scope.md", "# Mine\n", "e".repeat(64)]]);
  });

  it("closes the question about the other draft with nothing handed over", async () => {
    await opened();
    session({ binding: { draft: "content/drafts/other.md" } });
    const claim = vi.spyOn(useAgentStore(), "claim");
    await ask();
    await click(button(form(), HAND));
    await click(button(document.querySelector("[data-move-grant]")!.closest("[role=dialog]")!, "Cancel"));
    expect([document.querySelector("[data-move-grant]"), claim.mock.calls.length, prompt()]).toEqual([null, 0, ""]);
  });

  it("says why where it cannot be handed over", async () => {
    await opened();
    useAgentStore().session = null;
    await ask();
    expect([text(form().querySelector("[data-read-as-hand]")), button(form(), HAND).disabled]).toEqual(["The agent is not connected.", true]);
    session({ binding: null });
    useAgentStore().superseded = true;
    await settle();
    expect([text(form().querySelector("[data-read-as-hand]")), button(form(), HAND).disabled]).toEqual(["This conversation is open in another tab.", true]);
    useAgentStore().superseded = false;
  });

  // The claim is out until `done`.
  async function pressed() {
    let done: () => void = () => undefined;
    await opened();
    session({ binding: null });
    const claim = vi.spyOn(useAgentStore(), "claim").mockImplementation(() => new Promise((free) => (done = () => (session({}), free(null)))));
    await ask();
    await click(button(form(), HAND));
    return { claim, done: () => done() };
  }
  const HEAD = "Read this draft as the reader on a card";

  it("hands over and asks once, however often it is pressed", async () => {
    const { claim, done } = await pressed();
    expect(button(form(), "Handing over…").disabled).toBe(true);
    form().querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    done();
    await vi.waitFor(() => expect(prompt()).toContain(HEAD));
    expect([claim.mock.calls.length, prompt().split(HEAD).length]).toEqual([1, 2]);
  });

  it("can be neither cancelled nor closed while the draft is being handed over", async () => {
    const { done } = await pressed();
    expect(button(form(), "Cancel").disabled).toBe(true);
    await click(document.querySelector<HTMLElement>("[data-read-as]")!);
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(form()).not.toBeNull();
    done();
    await vi.waitFor(() => expect([form(), prompt().includes(HEAD)]).toEqual([null, true]));
  });

  it("asks for what was chosen when it was pressed", async () => {
    const { done } = await pressed();
    const part = form().querySelector<HTMLSelectElement>("[data-read-as-card]")!;
    part.value = "ece";
    part.dispatchEvent(new Event("change", { bubbles: true }));
    done();
    await vi.waitFor(() => expect(prompt()).toContain("Card: mine"));
  });

  it("shows no old refusal when the form is opened again", async () => {
    await opened();
    session({ binding: null });
    vi.spyOn(useAgentStore(), "claim").mockResolvedValue(refused("Another turn runs."));
    await ask();
    await click(button(form(), HAND));
    await click(button(form(), "Cancel"));
    await ask();
    expect(form().querySelector("[role=alert]")).toBeNull();
  });

  it("shows a refusal in the form", async () => {
    await opened();
    session({ binding: null });
    vi.spyOn(useAgentStore(), "claim").mockResolvedValue(refused("Another turn runs."));
    await ask();
    await click(button(form(), HAND));
    expect(text(form().querySelector("[role=alert]"))).toContain("could not send that");
    expect(prompt()).toBe("");
  });
});
