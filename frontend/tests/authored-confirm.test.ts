import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { authoredShown, confirmThen } from "@/authored/confirm";
import ConfirmWrite from "@/authored/ConfirmWrite.vue";
import { OFFLINE, PAUSE, useConfirmStore } from "@/stores/confirm";
import { useConsoleStore } from "@/stores/console";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { CONFIRMED, DRAFT, SNAPPED } from "./steps-data";

const ROUTE = "/api/draft/dossier/snapshot";
const GATE = { verb: "draft gate", command: "c", version: "1", notes: [], problem: null, files: [{ path: DRAFT, ok: false, citations: 2, unknown: [{ line: 3, citekey: "k", status: null }], outside: null, said: "1 of 2 citations is not a parsed paper in your corpus: sample_dt_sync_2023" }] };

function server(answers: Record<string, () => Promise<unknown>> = {}) {
  const fetcher = vi.fn((path: string, init?: RequestInit) => {
    const found = answers[path];
    if (found) return found();
    if (path === "/api/confirm") return answer({ ...CONFIRMED, text: `For ${String(init?.body)}` });
    if (path === ROUTE) return answer(SNAPPED);
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

function sent(fetcher: ReturnType<typeof server>, path: string): unknown[] {
  return fetcher.mock.calls.filter(([found]) => found === path).map(([, init]) => JSON.parse(String((init as RequestInit).body)));
}

describe("the confirmation store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(() => vi.useRealTimers());

  it("asks the server for the body, and posts only on go with the expect it gave", async () => {
    const fetcher = server();
    const store = useConfirmStore();
    const done = confirmThen(ROUTE, { draft: DRAFT, label: "before" }, { action: "Take snapshot" });
    await vi.waitFor(() => expect(store.confirmation).not.toBeNull());
    expect(sent(fetcher, "/api/confirm")).toEqual([{ route: ROUTE, body: { draft: DRAFT, label: "before" } }]);
    expect(sent(fetcher, ROUTE)).toEqual([]);
    await store.go();
    expect(await done).toEqual(SNAPPED);
    expect(sent(fetcher, ROUTE)).toEqual([{ draft: DRAFT, label: "before", expect: CONFIRMED.expect }]);
    expect(store.pending).toBeNull();
    expect(useConsoleStore().entries.map((entry) => [entry.command, entry.failed])).toEqual([[SNAPPED.payload.command, false]]);
  });

  it("sends nothing on cancel, and a second open settles the first with null", async () => {
    const fetcher = server();
    const store = useConfirmStore();
    const first = confirmThen(ROUTE, { draft: DRAFT, label: "a" }, { action: "Take snapshot" });
    const second = confirmThen(ROUTE, { draft: DRAFT, label: "b" }, { action: "Take snapshot" });
    expect(await first).toBeNull();
    store.cancel();
    expect(await second).toBeNull();
    await store.go();
    expect(sent(fetcher, ROUTE)).toEqual([]);
    expect(useConsoleStore().entries).toEqual([]);
  });

  it("waits for a required field, asks again a pause after typing, and remembers what was typed", async () => {
    vi.useFakeTimers();
    const fetcher = server();
    const store = useConfirmStore();
    const field = { name: "by", label: "Signed as", required: true, remember: "chitragupta.signoff.by" };
    void confirmThen(ROUTE, { draft: DRAFT }, { action: "Sign", field });
    expect(store.missing).toBe(true);
    expect(sent(fetcher, "/api/confirm")).toEqual([]);
    store.type("Ad");
    store.type("Ada");
    await vi.advanceTimersByTimeAsync(PAUSE);
    expect(sent(fetcher, "/api/confirm")).toEqual([{ route: ROUTE, body: { draft: DRAFT, by: "Ada" } }]);
    expect(localStorage.getItem("chitragupta.signoff.by")).toBe("Ada");
    store.type("");
    expect(store.body).toEqual({ draft: DRAFT });
    store.cancel();
    void confirmThen(ROUTE, { draft: DRAFT }, { action: "Sign", field });
    expect(store.body).toEqual({ draft: DRAFT });
    localStorage.setItem("chitragupta.signoff.by", "Ada");
    void confirmThen(ROUTE, { draft: DRAFT }, { action: "Sign", field });
    expect(store.body).toEqual({ draft: DRAFT, by: "Ada" });
    void confirmThen(ROUTE, { draft: DRAFT, by: "Bo" }, { action: "Sign", field });
    expect(store.body).toEqual({ draft: DRAFT, by: "Bo" });
  });

  it("asks before its field is filled where the server may have something to say first, and posts nothing it is told not to", async () => {
    const fetcher = server({ "/api/confirm": () => answer({ ...CONFIRMED, blocked: true }) });
    const store = useConfirmStore();
    void confirmThen(ROUTE, { draft: DRAFT }, { action: "Take a snapshot", field: { name: "label", label: "Label", required: true }, early: true });
    await vi.waitFor(() => expect(store.confirmation).not.toBeNull());
    expect(sent(fetcher, "/api/confirm")).toEqual([{ route: ROUTE, body: { draft: DRAFT } }]);
    await store.go();
    expect([sent(fetcher, ROUTE), store.pending]).toEqual([[], expect.anything()]);
  });

  it("ticks and unticks a choice, none ticked to begin with, asking again each time", async () => {
    const fetcher = server();
    const store = useConfirmStore();
    void confirmThen(ROUTE, { book: "b", unit: "u" }, { action: "Accept", choose: "sources" });
    expect(store.body).toEqual({ book: "b", unit: "u", sources: [] });
    store.toggle("k1");
    store.toggle("k2");
    store.toggle("k1");
    await vi.waitFor(() => expect(store.confirmation).not.toBeNull());
    expect(store.body.sources).toEqual(["k2"]);
    expect(sent(fetcher, "/api/confirm")).toHaveLength(4);
  });

  it("ticks and unticks a flag, absent to begin with, asking again each time", async () => {
    const fetcher = server();
    const store = useConfirmStore();
    void confirmThen(ROUTE, { draft: DRAFT, label: "x" }, { action: "Take a snapshot", flag: { name: "new_revision", label: "Also start a new revision pass" } });
    store.mark(true);
    expect(store.confirmation).toBeNull();
    store.mark(false);
    await vi.waitFor(() => expect(store.confirmation).not.toBeNull());
    const plain = { route: ROUTE, body: { draft: DRAFT, label: "x" } };
    expect(sent(fetcher, "/api/confirm")).toEqual([plain, { route: ROUTE, body: { ...plain.body, new_revision: true } }, plain]);
  });

  it("drops an answer for a body it no longer holds, and says a refusal or silence", async () => {
    let release: (value: unknown) => void = () => undefined;
    server({ "/api/confirm": () => new Promise((done) => (release = done)) });
    const store = useConfirmStore();
    void confirmThen(ROUTE, { book: "b" }, { action: "Accept", choose: "sources" });
    const stale = release;
    store.toggle("k1");
    stale(await answer(CONFIRMED));
    await settle();
    expect(store.confirmation).toBeNull();
    const refused = { refusal: { reason: "not_found", message: "No such book.", exit_code: 2 } };
    server({ "/api/confirm": () => answer(refused, 404) });
    await store.ask();
    expect(store.problem).toBe("No such book.");
    server({ "/api/confirm": () => Promise.reject(new TypeError("network")) });
    await store.ask();
    expect(store.problem).toBe(OFFLINE);
    store.body = { book: "c" };
    server({ "/api/confirm": () => Promise.reject(new TypeError("network")) });
    const asked = store.ask();
    store.body = { book: "d" };
    await asked;
    expect(store.problem).toBeNull();
  });

  it("fails with the write's refusal, and refuses go with no confirmation in hand", async () => {
    const refused = { refusal: { reason: "conflict", message: "This changed after you confirmed it.", exit_code: 1 } };
    const fetcher = server({ [ROUTE]: () => answer(refused, 409) });
    const store = useConfirmStore();
    const done = confirmThen(ROUTE, { draft: DRAFT, label: "x" }, { action: "Take snapshot" });
    await store.go();
    expect(sent(fetcher, ROUTE)).toEqual([]);
    await vi.waitFor(() => expect(store.confirmation).not.toBeNull());
    await store.go();
    await expect(done).rejects.toMatchObject({ detail: "This changed after you confirmed it." });
    expect(useConsoleStore().last).toMatchObject({ command: null, title: "draft dossier snapshot", text: "This changed after you confirmed it.", failed: true });
  });

  it("refuses a payload its leaf's schema does not hold", async () => {
    server({ [ROUTE]: () => answer({ ...SNAPPED, payload: { label: 5 } }) });
    const store = useConfirmStore();
    const done = confirmThen(ROUTE, { draft: DRAFT, label: "x" }, { action: "Take snapshot" });
    await vi.waitFor(() => expect(store.confirmation).not.toBeNull());
    await store.go();
    await expect(done).rejects.toMatchObject({ code: "shape" });
  });
});

describe("what a tier-4 answer says", () => {
  it("says the notes, or the done line, then the snapshot and the gate", () => {
    expect(authoredShown({ payload: { notes: ["n1"] }, snapshot: null, gate: null }, "Done.")).toEqual({ lines: ["n1"] });
    expect(authoredShown({ payload: {}, snapshot: "webapp-15-x", gate: GATE as never }, "Done.").lines).toEqual([
      "Done.",
      "A snapshot was taken first: webapp-15-x.",
      `${DRAFT}: FAIL.`,
      "Line 3: k",
    ]);
  });
});

describe("the confirmation dialog", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(unmountAll);

  async function opened(route: string, body: Record<string, unknown>, options: Parameters<typeof confirmThen>[2], confirmation: object) {
    server({ "/api/confirm": () => answer({ ...CONFIRMED, ...confirmation }) });
    await mountWithApp(ConfirmWrite, {}, "/");
    const done = confirmThen(route, body, options);
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-go]:not([disabled])")).not.toBeNull());
    return { done };
  }

  it("lists the details and the choices, none ticked, and ticks one on a click", async () => {
    await opened("/api/draft/unit/accept", { book: "b", unit: "u" }, { action: "Accept", choose: "sources" }, { details: ["It gates the draft."], choices: ["k1", "k2"] });
    expect(document.body.textContent).toContain("It gates the draft.");
    const boxes = [...document.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
    expect(boxes.map((box) => [box.value, box.checked])).toEqual([["k1", false], ["k2", false]]);
    boxes[1]!.click();
    await settle();
    expect(useConfirmStore().body.sources).toEqual(["k2"]);
  });

  it("says when the draft cites no source, and a refusal as an alert", async () => {
    await opened("/api/draft/unit/accept", { book: "b", unit: "u" }, { action: "Accept", choose: "sources" }, { choices: [] });
    expect(document.body.textContent).toContain("The draft cites no source.");
    useConfirmStore().problem = "No such book.";
    await settle();
    expect(document.querySelector('[role="alert"]')?.textContent).toBe("No such book.");
  });

  it("draws the flag as a labelled tick box, unticked, and posts it once ticked", async () => {
    const flag = { name: "new_revision", label: "Also start a new revision pass" };
    const { done } = await opened(ROUTE, { draft: DRAFT, label: "x" }, { action: "Take a snapshot", flag }, {});
    const box = document.querySelector<HTMLInputElement>('input[name="new_revision"]')!;
    expect([box.type, box.checked, box.closest("label")!.textContent!.trim()]).toEqual(["checkbox", false, flag.label]);
    box.click();
    await settle();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-go]:not([disabled])")).not.toBeNull());
    expect(box.checked).toBe(true);
    const fetcher = server();
    document.querySelector<HTMLButtonElement>("[data-confirm-go]")!.click();
    expect(await done).toEqual(SNAPPED);
    expect(sent(fetcher, ROUTE)).toEqual([{ draft: DRAFT, label: "x", new_revision: true, expect: CONFIRMED.expect }]);
  });

  it("keeps its button off with the server's reason, and gives it the server's words, which stay while it asks again", async () => {
    server({ "/api/confirm": () => answer({ ...CONFIRMED, text: "Nothing has changed since 003.", blocked: true }) });
    await mountWithApp(ConfirmWrite, {}, "/");
    const flag = { name: "new_revision", label: "Also start a new revision pass" };
    void confirmThen(ROUTE, { draft: DRAFT, label: "x" }, { action: "Take a snapshot", flag });
    await vi.waitFor(() => expect(document.body.textContent).toContain("Nothing has changed since 003."));
    const button = () => document.querySelector<HTMLButtonElement>("[data-confirm-go]")!;
    const drawn = () => [document.querySelector("h2")!.textContent, button().textContent, button().disabled];
    expect(drawn()).toEqual([CONFIRMED.title, "Take a snapshot", true]);
    expect(document.getElementById(button().getAttribute("aria-describedby")!)!.textContent).toBe("Nothing has changed since 003.");
    server({ "/api/confirm": () => answer({ ...CONFIRMED, title: "Start a revision pass?", action: "Start a revision pass" }) });
    document.querySelector<HTMLInputElement>('input[name="new_revision"]')!.click();
    await settle();
    await vi.waitFor(() => expect(drawn()).toEqual(["Start a revision pass?", "Start a revision pass", false]));
    expect(button().hasAttribute("aria-describedby")).toBe(false);
    server({ "/api/confirm": () => new Promise(() => undefined) });
    useConfirmStore().later();
    await settle();
    expect(drawn()).toEqual(["Start a revision pass?", "Start a revision pass", true]);
  });

  it("posts on Enter in its field, and Escape cancels with nothing sent", async () => {
    const field = { name: "label", label: "Label", required: true };
    const { done } = await opened(ROUTE, { draft: DRAFT, label: "x" }, { action: "Take snapshot", field }, {});
    document.querySelector("input")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(await done).toEqual(SNAPPED);
    const { done: second } = await opened(ROUTE, { draft: DRAFT, label: "y" }, { action: "Take snapshot", field }, {});
    document.querySelector("[data-confirm-write]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    expect(await second).toBeNull();
  });
});
