import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { buffers } from "@/editor/buffers";

import { settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { bodies, carried, plan, server, targets } from "./carry-data";
import { APPLY, button, choose, CITED, CLASH, dialog, input, PLAN, press, text } from "./carry-dialog-dom";
import { stubResizeObserver, unmountAll } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  withToken();
  buffers.clear();
});
afterEach(unmountAll);

function later() {
  let give!: (body: unknown) => void;
  const promise = new Promise((resolve) => (give = (body) => resolve({ ok: true, status: 200, json: () => Promise.resolve(body) })));
  return { answer: (() => promise) as never, give };
}

const REFUSED = { status: 422, body: { verb: "draft carry", command: "c", version: "1", notes: [], refusal: { reason: "refused", message: "survey.md would fail the gate after the carry.", exit_code: 1 } } };

describe("keeping the plan shown and the plan applied the same", () => {
  it("puts an answer back when its re-plan fails, so Apply sends the plan shown", async () => {
    const shown = plan({ choices: [CLASH], plan_digest: "e".repeat(64) });
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: shown }, REFUSED], [APPLY]: [{ body: carried() }], "/api/draft/figure": [{ body: "" }] });
    await dialog();
    await press("Next →");
    await choose('[data-choice] input[value="omit"]');
    expect(text("[data-carry-problem]")).toContain("would fail the gate");
    expect(input('[data-choice] input[value="rename"]').checked).toBe(true);
    expect(input('[data-choice] input[value="omit"]').checked).toBe(false);
    await press("Continue to review");
    await press("Copy now");
    const [sent] = bodies(fetcher, APPLY);
    expect(sent!.on_clash).toBeUndefined();
    expect(sent!.plan_digest).toBe("e".repeat(64));
  });

  it("puts a tick back when its re-plan fails", async () => {
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: plan({ choices: [CITED] }) }, REFUSED], [APPLY]: [{ body: carried() }], "/api/draft/figure": [{ body: "" }] });
    await dialog();
    await press("Next →");
    input("[data-brought]").click();
    await settle();
    expect(input("[data-brought]").checked).toBe(true);
    await press("Copy now");
    expect(bodies(fetcher, APPLY)[0]!.refs).toEqual({});
  });

  it("keeps only the latest re-plan's answer, busy until it comes, and disables the choices meanwhile", async () => {
    const [first, second] = [later(), later()];
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: plan({ choices: [CLASH] }) }, first.answer, second.answer], [APPLY]: [{ body: carried() }], "/api/draft/figure": [{ body: "" }] });
    await dialog();
    await press("Next →");
    await choose('[data-choice] input[value="omit"]');
    expect(input('[data-choice] input[value="reuse"]').disabled).toBe(true);
    input('[data-choice] input[value="reuse"]').dispatchEvent(new Event("change"));
    await settle();
    second.give(plan({ choices: [{ ...CLASH, taken: "reuse" }], plan_digest: "b".repeat(64) }));
    await settle();
    expect(button("Continue to review").disabled).toBe(false);
    first.give(plan({ choices: [{ ...CLASH, taken: "omit" }], plan_digest: "a".repeat(64) }));
    await settle();
    expect(input('[data-choice] input[value="reuse"]').checked).toBe(true);
    await press("Continue to review");
    await press("Copy now");
    const [sent] = bodies(fetcher, APPLY);
    expect([sent!.on_clash, sent!.plan_digest]).toEqual(["reuse", "b".repeat(64)]);
  });

  it("stays busy while an earlier re-plan answers after a later one was asked", async () => {
    const [first, second] = [later(), later()];
    server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: plan({ choices: [CLASH] }) }, first.answer, second.answer], "/api/draft/figure": [{ body: "" }] });
    await dialog();
    await press("Next →");
    await choose('[data-choice] input[value="omit"]');
    input('[data-choice] input[value="reuse"]').dispatchEvent(new Event("change"));
    await settle();
    first.give(REFUSED.body);
    await settle();
    expect(button("Continue to review").disabled).toBe(true);
    expect(document.querySelector("[data-carry-problem]")).toBeNull();
    second.give(plan({ choices: [{ ...CLASH, taken: "reuse" }] }));
    await settle();
    expect(button("Continue to review").disabled).toBe(false);
  });
});
