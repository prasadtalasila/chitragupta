import { afterEach, describe, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";
import { useHand } from "@/workspace/useHand";

import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

afterEach(unmountAll);

describe("handing a draft over", () => {
  it("is asked for once while it is under way, and again after a refusal", async () => {
    let found!: ReturnType<typeof useHand>;
    await mountWithApp({ setup: () => ((found = useHand(() => "content/drafts/a.md", () => false, () => undefined)), () => null) });
    let done: () => void = () => undefined;
    const claim = vi.spyOn(useAgentStore(), "claim").mockImplementation(() => new Promise((free) => (done = () => free({ code: "409" } as never))));
    void found.hand();
    found.handOrAsk();
    expect([claim.mock.calls.length, found.busy.value]).toEqual([1, true]);
    done();
    await settle();
    expect([found.busy.value, found.problem.value === ""]).toEqual([false, false]);
    void found.hand();
    expect(claim).toHaveBeenCalledTimes(2);
  });
});
