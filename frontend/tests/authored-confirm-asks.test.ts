import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { confirmThen } from "@/authored/confirm";
import ConfirmWrite from "@/authored/ConfirmWrite.vue";
import { PAUSE, useConfirmStore } from "@/stores/confirm";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { CONFIRMED, DRAFT, SNAPPED } from "./steps-data";

const ROUTE = "/api/draft/dossier/snapshot";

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

describe("a confirmation asked before its field is filled", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(() => vi.useRealTimers());

  it("asks before its field is filled where the server may have something to say first, and posts nothing it is told not to", async () => {
    const fetcher = server({ "/api/confirm": () => answer({ ...CONFIRMED, blocked: true }) });
    const store = useConfirmStore();
    void confirmThen(ROUTE, { draft: DRAFT }, { action: "Take a snapshot", field: { name: "label", label: "Label", required: true }, early: true });
    await vi.waitFor(() => expect(store.confirmation).not.toBeNull());
    expect(sent(fetcher, "/api/confirm")).toEqual([{ route: ROUTE, body: { draft: DRAFT } }]);
    await store.go();
    expect([sent(fetcher, ROUTE), store.pending]).toEqual([[], expect.anything()]);
  });

  it("gives a late answer to the dialog that asked, not to one opened since for the same body", async () => {
    const waiting: ((value: unknown) => void)[] = [];
    server({ "/api/confirm": () => new Promise((done) => waiting.push(done)) });
    const store = useConfirmStore();
    void confirmThen(ROUTE, { draft: DRAFT }, { action: "Take a snapshot", early: true, field: { name: "label", label: "Label", required: true } });
    await vi.waitFor(() => expect(waiting).toHaveLength(1));
    store.cancel();
    void confirmThen("/api/draft/dossier/stamp", { draft: DRAFT }, { action: "Stamp" });
    await vi.waitFor(() => expect(waiting).toHaveLength(2));
    waiting[0]!(await answer(CONFIRMED));
    await settle();
    expect([store.confirmation, store.last, store.asking]).toEqual([null, null, true]);
    waiting[1]!(await answer({ refusal: { reason: "refused", message: "No dossier.", exit_code: 1 } }, 400));
    await vi.waitFor(() => expect(store.problem).toBe("No dossier."));
    expect(store.asking).toBe(false);
  });

  it("asks nothing more once its field is emptied while an answer is on its way", async () => {
    vi.useFakeTimers();
    server({ "/api/confirm": () => new Promise(() => undefined) });
    const store = useConfirmStore();
    void confirmThen(ROUTE, { draft: DRAFT, label: "x" }, { action: "Sign", field: { name: "label", label: "Label", required: true } });
    expect(store.asking).toBe(true);
    store.type("");
    await vi.advanceTimersByTimeAsync(PAUSE);
    expect(store.asking).toBe(false);
  });
});

describe("a dialog whose write has nothing to do", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(unmountAll);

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

  it("says it is checking while the server is asked, and then reads out why its button is off", async () => {
    let release: (value: unknown) => void = () => undefined;
    server({ "/api/confirm": () => new Promise((done) => (release = done)) });
    await mountWithApp(ConfirmWrite, {}, "/");
    const field = { name: "label", label: "Label", required: true };
    void confirmThen(ROUTE, { draft: DRAFT }, { action: "Take a snapshot", field, early: true });
    await settle();
    const status = () => document.querySelector('[data-confirm-write] [role="status"]')!;
    const region = status();
    expect(document.querySelector("[data-confirm-write]")!.textContent).toContain("Checking what this writes…");
    expect(region.textContent).toBe("");
    release(await answer({ ...CONFIRMED, text: "Nothing to take.", blocked: true }));
    await vi.waitFor(() => expect(region.textContent).toBe("Nothing to take."));
    useConfirmStore().type("x");
    await settle();
    expect([status() === region, region.textContent]).toEqual([true, "Nothing to take."]);
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write]")!.textContent).toContain("Checking"));
    server();
    await useConfirmStore().ask();
    await settle();
    expect(region.textContent).toBe("");
  });
});
