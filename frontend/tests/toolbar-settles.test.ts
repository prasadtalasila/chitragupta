import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { answer } from "./corpus-data";
import { REPLIES, reset } from "./held-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { all, find, pageAt, type Reply, shown, words } from "./pages-dom";
import { stepsAnswer, stepsEntry } from "./steps-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  reset();
});
afterEach(unmountAll);

const names = () => all("[data-tool-id]").map((found) => found.dataset.toolId);
const hidden = () => [...all("[data-tool-id]"), find("[data-more]")].map((found) => found.closest(".invisible") !== null);
const STEPS = "/api/draft/dossier/status?draft";

function held() {
  let done!: (found: unknown) => void;
  const waits = new Promise((resolve) => (done = resolve));
  return { reply: (() => waits) as Reply, answers: done };
}

describe("the draft's toolbar while its page loads", () => {
  it("offers no tool until the steps say which there are, so none moves from under a press", async () => {
    const steps = held();
    await pageAt(observer, "step=content", { ...REPLIES, [STEPS]: steps.reply });
    await shown();
    expect(names()[0]).toBe("hand");
    expect(new Set(hidden())).toEqual(new Set([true]));
    expect(find("[data-mode=edit]").closest(".invisible")).toBeNull();
    steps.answers(await answer(stepsAnswer(stepsEntry({ stage: "draft" }))));
    await shown();
    expect(names().slice(0, 2)).toEqual(["revise", "hand"]);
    expect(new Set(hidden())).toEqual(new Set([false]));
  });

  it("offers them without the steps when those cannot be read", async () => {
    await pageAt(observer, "step=content", { ...REPLIES, [STEPS]: () => answer({ detail: "boom" }, 500) });
    await shown();
    expect(new Set(hidden())).toEqual(new Set([false]));
  });

  it("waits for the text too, which can put the strip of an unwritten draft above it", async () => {
    const text = held();
    await pageAt(observer, "step=content", { ...REPLIES, "/api/draft/text?": text.reply });
    await shown();
    expect(new Set(hidden())).toEqual(new Set([true]));
    text.answers(await REPLIES["/api/draft/text?"]!("/api/draft/text?draft=x", {}));
    await shown();
    expect(new Set(hidden())).toEqual(new Set([false]));
    expect(words(find("[data-hand]"))).toBe("Hand to agent");
  });
});
