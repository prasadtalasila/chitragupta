import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import NewDraftDialog from "@/landing/NewDraftDialog.vue";
import { GENRES } from "@/landing/genres";

import { button, choose, expectNoNumberedReference, settle, stubLanding, text } from "./landing-dom";
import { mountWithApp, unmountAll } from "./helpers";
import { advanced, alert, create, dialog, field, INIT, labelled, reasons, say, sentTo, tick, type, watching } from "./new-draft-dom";
import { change } from "./reader-dom";

const SURVEY = GENRES[0]!;

beforeEach(() => {
  watching(stubLanding());
});

afterEach(unmountAll);

const SELECTED = '[role="tab"][aria-selected="true"]';

async function cancelled() {
  button("Create draft").click();
  await settle();
  await vi.waitFor(() => expect(document.querySelector("[data-confirm-go]")).not.toBeNull());
  button("Cancel").click();
  await settle();
}

describe("the new draft dialog, Simple", () => {
  it("suggests a file from the title until the file is edited, and says why Create waits", async () => {
    await dialog();
    expect(text()).toContain("Nothing goes to the agent until you hand it over.");
    expect(button("Create draft").disabled).toBe(true);
    expect(reasons()).toEqual(["Title is empty: give the draft a title", "File is empty: give the draft a path"]);
    await say("Title", "Twin state sync");
    expect(field("File").value).toBe("content/drafts/twin-state-sync.md");
    type(field("File"), "content/drafts/twins/survey.md");
    await say("Title", "Another");
    expect(field("File").value).toBe("content/drafts/twins/survey.md");
    expect(button("Create draft").disabled).toBe(false);
    expect(reasons()).toEqual([]);
    expect(text()).toContain("A draft that may gain figures is best in its own directory");
    expect(document.querySelector(SELECTED)?.textContent).toBe("Simple");
  });

  it("creates once on the confirmed call, never binds the agent, and opens the draft", async () => {
    const { fetcher, agent, router } = await dialog();
    const claim = vi.spyOn(agent, "claim");
    const send = vi.spyOn(agent, "send");
    await say("Title", "Twin");
    await say("What is it about?", " Sync ");
    await create();
    expect(sentTo(fetcher, INIT)).toEqual([{ draft: "content/drafts/twin.md", genre: "survey", title: "Twin", topic: "Sync", expect: "e".repeat(64) }]);
    expect(claim).not.toHaveBeenCalled();
    expect(send).not.toHaveBeenCalled();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/drafts/twin"), { timeout: 3000 });
    expect(router.currentRoute.value.query).toEqual({});
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("asks for a skeleton first when that is chosen, and opens its step", async () => {
    const { fetcher, router } = await dialog();
    await say("Title", "Twin");
    expect(document.querySelector("[data-write-first]")!.textContent).toContain("What should the agent write first?");
    for (const first of ["true", "false", "true"]) {
      document.querySelector<HTMLInputElement>(`[data-write-first] input[value="${first}"]`)!.click();
      await settle();
    }
    await create();
    expect(sentTo(fetcher, INIT)[0]).toMatchObject({ skeleton: true });
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "skeleton" }), { timeout: 3000 });
  });

  it("keeps the dialog open with the server's words when it refuses", async () => {
    const words = "content/drafts/twin.md exists already.";
    const { router } = await dialog({ init: { status: 409, body: { refusal: { reason: "conflict", message: words, exit_code: 1 } } } });
    await say("Title", "Twin");
    await create();
    expect(alert()).toBe(words);
    expect(router.currentRoute.value.path).toBe("/");
    expect(button("Create draft").disabled).toBe(false);
    expectNoNumberedReference();
  });

  it("keeps the dialog open and says why when the draft cannot be opened after it is created", async () => {
    const { router } = await dialog();
    vi.spyOn(router, "push").mockRejectedValue(new Error("navigation failed"));
    await say("Title", "Twin");
    await create();
    expect(document.querySelector('[role="dialog"]')).not.toBeNull();
    expect(alert()).not.toBe("");
    expect(button("Create draft").disabled).toBe(false);
  });

  it("stays put when the confirmation is cancelled", async () => {
    const { fetcher, router } = await dialog();
    await say("Title", "Twin");
    await cancelled();
    expect(sentTo(fetcher, INIT)).toEqual([]);
    expect(router.currentRoute.value.path).toBe("/");
    expect(document.querySelector('[role="dialog"]')).not.toBeNull();
    expect(alert()).toBe("");
    expect(document.querySelector(SELECTED)?.textContent).toBe("Simple");
  });

  it("ignores Enter while Create is disabled", async () => {
    const { fetcher } = await dialog();
    document.querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
    await settle();
    expect(fetcher.mock.calls.some(([path]) => path === "/api/confirm")).toBe(false);
  });

  it("starts empty each time it opens", async () => {
    await dialog({ init: { status: 409, body: { refusal: { reason: "conflict", message: "exists", exit_code: 1 } } } });
    await say("Title", "Twin");
    await create();
    button("Close").click();
    await settle();
    (document.querySelector('[data-genre="survey"]') as HTMLButtonElement).click();
    await vi.dynamicImportSettled();
    await settle();
    expect([field("Title").value, field("File").value, alert()]).toEqual(["", "", ""]);
  });

  it("stays closed until asked", async () => {
    await mountWithApp({ render: () => h(NewDraftDialog, { open: false, genre: SURVEY }) });
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });
});

describe("the new draft dialog, Advanced", () => {
  it("keeps what was typed across Next and Back and offers the four steps", async () => {
    await dialog();
    await say("Title", "Twin");
    await advanced();
    expect([...document.querySelectorAll('[role="tab"]')].map((found) => found.textContent)).toEqual(["Simple", "Advanced", "1 Basics", "2 Reader & scope", "3 Argument", "4 Outline"]);
    expect(button("Back")).toBeUndefined();
    button("Next").click();
    await settle();
    await say("Who is the reader?", "Engineers");
    button("Next").click();
    await settle();
    await say("Question", "Why?");
    button("Next").click();
    await settle();
    expect(button("Next")).toBeUndefined();
    button("Back").click();
    await settle();
    button("Back").click();
    await settle();
    expect(field("Who is the reader?").value).toBe("Engineers");
    await choose("3 Argument");
    expect(field("Question").value).toBe("Why?");
    await choose("1 Basics");
    expect(field("Title").value).toBe("Twin");
  });

  it("holds Next while the basics are incomplete", async () => {
    await dialog();
    await advanced();
    expect(button("Next").disabled).toBe(true);
    expect(reasons()).toHaveLength(2);
    await say("Title", "Twin");
    expect(button("Next").disabled).toBe(false);
  });

  it("creates with the scope and the argument typed in the earlier steps", async () => {
    const { fetcher } = await dialog();
    await say("Title", "Twin");
    await advanced("2 Reader & scope");
    for (const [label, value] of [["Who is the reader?", "Engineers"], ["Covers", "Sync"], ["Does not cover", "Security"]] as const) await say(label, value);
    await change(document.querySelector<HTMLSelectElement>("[data-new-draft-language]")!, "en-GB");
    await choose("3 Argument");
    for (const [label, value] of [["Condition", "c"], ["Consequence", "d"], ["Question", "q"], ["Key terms", "twin\nshadow"], ["Objections", "Too broad | Model types"]] as const) await say(label, value);
    await choose("4 Outline");
    await create();
    expect(sentTo(fetcher, INIT)[0]).toEqual({
      draft: "content/drafts/twin.md",
      genre: "survey",
      title: "Twin",
      scope: { reader: "Engineers", covers: "Sync", does_not_cover: "Security", language: "en-GB", condition: "c", consequence: "d", question: "q", key_terms: ["twin", "shadow"], objections: [["Too broad", "Model types"]] },
      expect: "e".repeat(64),
    });
  });

  it("creates with the outline and the figure option, and opens the outline with Retrieval", async () => {
    const { fetcher, router } = await dialog();
    await say("Title", "Twin");
    await advanced("4 Outline");
    expect([...document.querySelectorAll("th")].map((cell) => cell.textContent)).toEqual(["Section", "Brief", "Claims", "Queries", "Remove"]);
    type(labelled("Section 1: heading"), "Model types");
    type(labelled("Section 1: queries, one per line"), "q1\nq2");
    button("Add section").click();
    await settle();
    type(labelled("Section 2: heading"), "Open problems");
    type(labelled("Section 2: claims, one per line"), "a claim");
    type(labelled("Section 2: brief"), "why");
    await tick("Figure conventions");
    await create();
    expect(sentTo(fetcher, INIT)[0]).toEqual({
      draft: "content/drafts/twin.md",
      genre: "survey",
      title: "Twin",
      sections: [
        { heading: "Model types", brief: "", claims: [], queries: ["q1", "q2"] },
        { heading: "Open problems", brief: "why", claims: ["a claim"], queries: [] },
      ],
      figure_conventions: true,
      expect: "e".repeat(64),
    });
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/drafts/twin"), { timeout: 3000 });
    expect(router.currentRoute.value.query).toEqual({ step: "outline", retrieval: "open" });
  });

  it("removes the row asked for and no other", async () => {
    await dialog();
    await advanced("4 Outline");
    type(labelled("Section 1: heading"), "First");
    button("Add section").click();
    await settle();
    type(labelled("Section 2: heading"), "Second");
    button("Remove section 1").click();
    await settle();
    expect(document.querySelectorAll('[aria-label^="Remove section"]').length).toBe(1);
    expect(labelled("Section 1: heading").value).toBe("Second");
  });

  it("names a section with nothing in it and holds Create", async () => {
    await dialog();
    await say("Title", "Twin");
    await advanced("4 Outline");
    type(labelled("Section 1: heading"), "Model types");
    await settle();
    expect(reasons()).toEqual(["Model types is empty: give it a brief, a claim or a query"]);
    expect(button("Create draft").disabled).toBe(true);
    type(labelled("Section 1: queries, one per line"), "battery model");
    await settle();
    expect(button("Create draft").disabled).toBe(false);
  });

  it("keeps Advanced when the confirmation is cancelled", async () => {
    await dialog();
    await say("Title", "Twin");
    await advanced("4 Outline");
    await cancelled();
    expect([...document.querySelectorAll(SELECTED)].map((found) => found.textContent)).toEqual(["Advanced", "4 Outline"]);
  });

  it("offers no style and no figures for a digest", async () => {
    await dialog({}, "digest");
    await advanced("4 Outline");
    expect(text()).not.toContain("Learn the style");
    expect(text()).not.toContain("Figure conventions");
    expect(document.querySelector("fieldset")).toBeNull();
  });

  it("offers the style but not figures for a tutorial", async () => {
    await dialog({}, "tutorial");
    await advanced("4 Outline");
    expect(text()).toContain("Learn the style from example papers");
    expect(text()).not.toContain("Figure conventions");
  });
});
