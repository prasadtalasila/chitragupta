import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { useShellStore } from "@/stores/shell";

import { asked, at, confirmed, find, idle, press } from "./backups-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CONFIRMED, DRAFT, SNAPPED, type StepsPlan } from "./steps-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const SNAPSHOT = "/api/draft/dossier/snapshot";
const SINCE = "No text, TikZ figure or dossier note has changed since 005, sent to supervisor";
const said = `${SINCE}. No new version was taken. A new revision pass was started: before.`;
const nothing = { ...CONFIRMED, text: `${SINCE}, so there is no new version to take.`, blocked: true };
const held = { ...SNAPPED.payload, snapshot: "005-sent-to-supervisor", label: "sent to supervisor", taken: false, said };

it("says that nothing changed as the dialog opens, and what was started once the pass is, with no row shaded", async () => {
  const writes: NonNullable<StepsPlan["writes"]> = { "/api/confirm": { status: 200, body: nothing }, [SNAPSHOT]: { status: 200, body: { ...SNAPPED, payload: held } } };
  const { bodies } = await at(observer, { writes });
  const top = () => find("[data-versions-snapshot]");
  press(top());
  await vi.waitFor(() => expect(find("[data-confirm-write]").textContent).toContain(nothing.text));
  expect(bodies("/api/confirm")).toEqual([{ route: SNAPSHOT, body: { draft: DRAFT } }]);
  expect(find("[data-confirm-go]").disabled).toBe(true);
  writes["/api/confirm"] = { status: 200, body: { ...CONFIRMED, action: "Start a revision pass" } };
  find('[data-confirm-write] input[name="new_revision"]').click();
  const label = find<HTMLInputElement>('[data-confirm-write] input[name="label"]');
  label.value = "before";
  label.dispatchEvent(new Event("input"));
  await settle();
  await asked();
  expect(find("[data-confirm-go]").textContent).toBe("Start a revision pass");
  await confirmed();
  await idle();
  expect(bodies(SNAPSHOT)).toEqual([{ draft: DRAFT, label: "before", new_revision: true, expect: CONFIRMED.expect }]);
  expect([find("[data-versions-done]").textContent, useShellStore().said]).toEqual([said, said]);
  expect(find("[data-version][data-new]")).toBeNull();
  expect(document.activeElement).toBe(top());
});
