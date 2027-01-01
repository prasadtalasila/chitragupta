import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { unmountAll } from "./helpers";
import { button, choose, settle, stubLanding } from "./landing-dom";
import { advanced, create, dialog, INIT, reasons, say, sentTo, type, watching } from "./new-draft-dom";
import { change } from "./reader-dom";

beforeEach(() => {
  watching(stubLanding());
});
afterEach(unmountAll);

const STEP = "2 Reader & scope";
const OTHER = "Other…";
const MALFORMED = "Language is not a language tag: use a form like en-GB";

const list = () => document.querySelector<HTMLSelectElement>("[data-new-draft-language]")!;
const tag = () => document.querySelector<HTMLInputElement>("[data-new-draft-tag]");
const chosen = () => list().selectedOptions[0]!.text.trim();

async function onStep() {
  const shown = await dialog();
  await say("Title", "Twin");
  await advanced(STEP);
  return shown;
}

async function typed(words: string): Promise<void> {
  type(tag()!, words);
  await settle();
}

async function sent(fetcher: Awaited<ReturnType<typeof dialog>>["fetcher"]) {
  await choose("4 Outline");
  await create();
  return sentTo(fetcher, INIT)[0];
}

describe("the language of a new draft", () => {
  it("is a list that starts at Settle later, which sends none", async () => {
    const { fetcher } = await onStep();
    expect(list().closest("label")!.childNodes[0]!.textContent!.trim()).toBe("Language");
    expect([...list().options].map((one) => one.text.trim())).toEqual(["Settle later", "British English (en-GB)", "American English (en-US)", "Indian English (en-IN)", OTHER]);
    expect([chosen(), tag()]).toEqual(["Settle later", null]);
    expect(await sent(fetcher)).not.toHaveProperty("scope");
  });

  it.each(["en-GB", "en-US", "en-IN"])("sends the one chosen: %s", async (language) => {
    const { fetcher } = await onStep();
    await change(list(), language);
    expect(tag()).toBeNull();
    expect(await sent(fetcher)).toMatchObject({ scope: { language } });
  });

  it("takes another tag in a box, and holds Next for one that is malformed", async () => {
    const { fetcher } = await onStep();
    await change(list(), OTHER);
    expect(tag()!.closest("label")!.textContent!.trim()).toBe("Language tag, such as de-DE");
    await typed("German");
    expect([reasons(), button("Next").disabled]).toEqual([[MALFORMED], true]);
    await typed(" de-DE ");
    expect([reasons(), button("Next").disabled]).toEqual([[], false]);
    expect(await sent(fetcher)).toMatchObject({ scope: { language: "de-DE" } });
  });

  it("sends none for Other… with an empty box, and waits for nothing", async () => {
    const { fetcher } = await onStep();
    await change(list(), OTHER);
    expect(reasons()).toEqual([]);
    expect(await sent(fetcher)).not.toHaveProperty("scope");
  });

  it("does not hold a listed choice for a malformed tag typed before it", async () => {
    await onStep();
    await change(list(), OTHER);
    await typed("German");
    await change(list(), "en-GB");
    expect(reasons()).toEqual([]);
  });

  it("keeps the choice and the typed tag across the steps and the modes, and sends none from Simple", async () => {
    const { fetcher } = await onStep();
    await change(list(), OTHER);
    await typed("de-DE");
    for (const next of ["3 Argument", STEP, "Simple", "Advanced"]) await choose(next);
    expect([chosen(), tag()!.value]).toEqual([OTHER, "de-DE"]);
    await choose("Simple");
    expect(list()).toBeNull();
    await create();
    expect(sentTo(fetcher, INIT)[0]).not.toHaveProperty("scope");
  });
});
