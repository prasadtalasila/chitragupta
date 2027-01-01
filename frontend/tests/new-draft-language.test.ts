import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { unmountAll } from "./helpers";
import { button, choose, stubLanding } from "./landing-dom";
import { advanced, create, dialog, INIT, reasons, say, sentTo, watching } from "./new-draft-dom";
import { change } from "./reader-dom";

beforeEach(() => {
  watching(stubLanding());
});
afterEach(unmountAll);

const STEP = "2 Reader & scope";

const list = () => document.querySelector<HTMLSelectElement>("[data-new-draft-language]")!;
const chosen = () => list().selectedOptions[0]!.text.trim();

async function onStep() {
  const shown = await dialog();
  await say("Title", "Twin");
  await advanced(STEP);
  return shown;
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
    expect([...list().options].map((one) => one.text.trim())).toEqual(["Settle later", "British English (en-GB)", "American English (en-US)", "Indian English (en-IN)"]);
    expect(chosen()).toBe("Settle later");
    expect(await sent(fetcher)).not.toHaveProperty("scope");
  });

  it.each(["en-GB", "en-US", "en-IN"])("sends the one chosen: %s", async (language) => {
    const { fetcher } = await onStep();
    await change(list(), language);
    expect(await sent(fetcher)).toMatchObject({ scope: { language } });
  });

  it("goes back to Settle later, and then sends none", async () => {
    const { fetcher } = await onStep();
    for (const language of ["en-GB", ""]) await change(list(), language);
    expect([chosen(), reasons(), button("Next").disabled]).toEqual(["Settle later", [], false]);
    expect(await sent(fetcher)).not.toHaveProperty("scope");
  });

  it("keeps the choice across the steps and the modes, and sends none from Simple", async () => {
    const { fetcher } = await onStep();
    await change(list(), "en-IN");
    for (const next of ["3 Argument", STEP, "Simple", "Advanced"]) await choose(next);
    expect(chosen()).toBe("Indian English (en-IN)");
    await choose("Simple");
    expect(list()).toBeNull();
    await create();
    expect(sentTo(fetcher, INIT)[0]).not.toHaveProperty("scope");
  });
});
