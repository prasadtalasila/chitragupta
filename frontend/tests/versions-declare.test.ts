import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { tintOf } from "@/document/tint";
import { fieldsOf } from "@/runs/fields";
import { resolve } from "@/runs/runs";
import { specFor } from "@/runs/specs";
import CommandForm from "@/runs/CommandForm.vue";
import { setShowsAgentRuns } from "@/versions/format";
import { stepOf } from "@/workspace/catalogue";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";
import { agentRun, versionEntry } from "./versions-data";

const DECLARE = "/api/draft/dossier/declare-author";
const HISTORY = [versionEntry(1, { label: "sent" }), agentRun(2, "end", "draft-reviser"), versionEntry(3, { label: "plain", has_dossier: false })];

let observer: ReturnType<typeof stubResizeObserver>;

function versions(entries = HISTORY) {
  return { verb: "draft dossier versions", command: "c", version: "9", dossier_versions: entries, hidden: 1, notes: [] };
}

function box(name: string): HTMLInputElement {
  return document.querySelector<HTMLInputElement>(`#command-field-${name}`)!;
}

async function formShown(): Promise<void> {
  await vi.waitFor(() => expect(box("author")).not.toBeNull());
}

function press(selector: string): void {
  document.querySelector<HTMLButtonElement>(selector)!.click();
}

async function declareAgents(): Promise<void> {
  await formShown();
  box("author").value = "agents";
  box("author").dispatchEvent(new Event("input"));
  press("[data-run-form] form button[type=submit]");
  await vi.waitFor(() => expect(document.querySelector("[data-confirm-go]:not([disabled])")).not.toBeNull(), { timeout: 2000 });
}

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  setShowsAgentRuns(DRAFT, false);
  tintOf(DRAFT).on = false;
  unmountAll();
  document.body.innerHTML = "";
});

describe("Declare author… on the Versions screen", () => {
  it("opens the form with no snapshot from the top, one left from a row included", async () => {
    const { router } = await stepsAt(observer, 1440, { versions: versions() }, "?step=versions&at=001-sent");
    expect(document.querySelector("[data-versions-declare]")!.textContent).toBe("Declare author…");
    press("[data-versions-declare]");
    await formShown();
    expect(router.currentRoute.value.query.step).toBe("declare-author");
    expect("at" in router.currentRoute.value.query).toBe(false);
    expect([box("author").value, box("at").value, box("unrecorded").checked]).toEqual(["", "", false]);
    expect(box("draft")).toBeNull();
  });

  it("opens it with the row's folder filled in, on a row with no dossier too", async () => {
    const { router } = await stepsAt(observer, 1440, { versions: versions() }, "?step=versions");
    const buttons = document.querySelectorAll<HTMLButtonElement>("[data-version-declare]");
    expect([...buttons].map((button) => button.textContent)).toEqual(["Declare author…", "Declare author…"]);
    buttons[0]!.click();
    await formShown();
    expect(router.currentRoute.value.query).toMatchObject({ step: "declare-author", at: "003-plain" });
    expect(box("at").value).toBe("003-plain");
  });

  it("is there when the draft has no snapshot, and not when the list cannot be read", async () => {
    await stepsAt(observer, 1440, { versions: versions([]) }, "?step=versions");
    expect(document.querySelector("[data-versions-declare]")).not.toBeNull();
    unmountAll();
    observer = stubLanding();
    await stepsAt(observer, 1440, { versions: 500 }, "?step=versions");
    expect(document.querySelector("[data-versions-declare]")).toBeNull();
  });
});

describe("the Declare author step", () => {
  it("is a backup step in words, outside the guided ones", () => {
    expect(stepOf("declare-author")).toMatchObject({ group: "backup", label: "Declare author", view: "runs", runs: [`POST ${DECLARE}`], guided: false });
  });

  it("lists the snapshots in its At field as Against does, agent runs under the draft's setting", async () => {
    setActivePinia(createPinia());
    await stepsAt(observer, 1440, { versions: versions() }, "?step=declare-author");
    await formShown();
    const offered = () => [...document.querySelectorAll("#command-field-at-suggest option")].map((option) => option.getAttribute("value"));
    await vi.waitFor(() => expect(offered()).toEqual(["003-plain", "001-sent"]));
    expect(document.querySelector('label[for="command-field-at"]')!.textContent).toBe("Up to snapshot");
    setShowsAgentRuns(DRAFT, true);
    const { view } = resolve(`POST ${DECLARE}`);
    const fields = fieldsOf(await specFor(view.leaf), view).filter((field) => field.name === "at");
    unmountAll();
    const wrapper = mount(CommandForm, { props: { fields, problems: {}, busy: false, draft: DRAFT, modelValue: { at: "" } }, attachTo: document.body, global: { plugins: [createPinia()] } });
    await flushPromises();
    await vi.waitFor(() => expect(offered()).toEqual(["003-plain", "002", "001-sent"]));
    wrapper.unmount();
  });

  it("takes the author tint off once the declaration is written, and not when it is cancelled", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { versions: versions() }, "?step=declare-author");
    tintOf(DRAFT).on = true;
    await declareAgents();
    press("[data-confirm-cancel]");
    await settle();
    expect(tintOf(DRAFT).on).toBe(true);
    await declareAgents();
    press("[data-confirm-go]");
    await vi.waitFor(() => expect(calls(fetcher, DECLARE)).toBe(1));
    await vi.waitFor(() => expect(tintOf(DRAFT).on).toBe(false));
  });

  it("leaves the tint on after another step's write", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=skeleton");
    tintOf(DRAFT).on = true;
    await vi.waitFor(() => expect(document.querySelector("[data-run-form] form button[type=submit]")).not.toBeNull());
    const before = calls(fetcher, "steps=true");
    press("[data-run-form] form button[type=submit]");
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-go]:not([disabled])")).not.toBeNull(), { timeout: 2000 });
    press("[data-confirm-go]");
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    expect(tintOf(DRAFT).on).toBe(true);
  });
});
