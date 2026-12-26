import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useCheckRuns } from "@/checks/runs";
import { useShellStore } from "@/stores/shell";

import { all, checksAt, find, finding, held, open, press, row, shown, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const read = (aid: string) => `/api/review/results?${new URLSearchParams({ draft: DRAFT, aid })}`;

describe("an answer that comes late", () => {
  it("is dropped once another check is open", async () => {
    const { fetcher } = await checksAt(observer, { findings: { quotation: [finding("q")], uncited: [finding("u")] } }, "&check=synthesis");
    const release = held(fetcher, read("quotation"));
    row("quotation").click();
    await shown();
    expect([open(), find("[data-check-detail]").getAttribute("aria-busy"), all("[data-finding]")]).toEqual(["quotation", "true", []]);
    await press(row("uncited"));
    release();
    await shown();
    expect([open(), words(find("[data-finding] p"))]).toEqual(["uncited", "Sentence u"]);
  });

  it("says nothing of a read that failed after another check was opened", async () => {
    const { fetcher } = await checksAt(observer, {}, "&check=synthesis");
    const answered = fetcher.getMockImplementation()!;
    let fail: (error: Error) => void = () => undefined;
    fetcher.mockImplementation((path: string) => (path === read("quotation") ? new Promise((_, no) => (fail = no)) : answered(path)));
    row("quotation").click();
    await shown();
    await press(row("uncited"));
    fail(new TypeError("network"));
    await shown();
    expect(find("[data-checks] [role=alert]")).toBeNull();
  });

  it("keeps the list when a later read fails", async () => {
    const { plan } = await checksAt(observer, {}, "&check=synthesis");
    plan.unread = true;
    await press(row("uncited"));
    expect([open(), all("[data-check]").length, words(find("[data-checks] [role=alert]"))]).toEqual(["uncited", 8, "The list could not load (500: boom)."]);
    expect(find("[data-check-detail]").hasAttribute("aria-busy")).toBe(false);
  });
});

describe("a run that has just ended", () => {
  const RESULTS = "/api/review/results?";

  it("is shown as running until its new result is there", async () => {
    const { fetcher } = await checksAt(observer, {}, "&check=provenance");
    const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => Promise<Response>;
    let release: () => void = () => undefined;
    fetcher.mockImplementation((path: string, init?: RequestInit) => (path.startsWith(RESULTS) ? new Promise<void>((free) => (release = free)).then(() => answered(path)) : answered(path, init)));
    await press("[data-check-run]");
    expect([words(row("provenance")), words(find("[data-check-said]"))]).toEqual(["Provenance running", "Not run yet."]);
    release();
    await shown();
    expect([words(row("provenance")), words(find("[data-check-said]"))]).toEqual(["Provenance", "The new provenance result."]);
  });

  it("announces its own new sentence though another check was opened as it ended", async () => {
    const { fetcher } = await checksAt(observer, { findings: { synthesis: [finding("s")] } }, "&check=uncited");
    const release = held(fetcher, read("uncited"));
    await press("[data-check-run]");
    row("synthesis").click();
    await shown();
    release();
    await shown();
    expect(useShellStore().said).toBe("Uncited: The new uncited result.");
    expect([open(), words(find("[data-finding] p"))]).toEqual(["synthesis", "Sentence s"]);
  });

  it("lets the check opened meanwhile read its findings anew", async () => {
    const { fetcher } = await checksAt(observer, { findings: { synthesis: [finding("s")] } }, "&check=uncited");
    const release = held(fetcher, "/api/review/uncited/write");
    await press("[data-check-run]");
    const late = held(fetcher, read("synthesis"));
    row("synthesis").click();
    await shown();
    release();
    await shown();
    expect([words(row("uncited")), all("[data-finding]")]).toEqual(["Uncited", []]);
    late();
    await shown();
    expect(words(find("[data-finding] p"))).toBe("Sentence s");
  });

  it("is read by the page itself when its own read fails", async () => {
    const { plan, fetcher } = await checksAt(observer, {}, "&check=uncited");
    const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => Promise<Response>;
    fetcher.mockImplementation((path: string, init?: RequestInit) => {
      if (path.endsWith("/write")) plan.unread = true;
      return answered(path, init);
    });
    await press("[data-check-run]");
    await shown();
    expect([words(find("[data-checks] [role=alert]")), words(find("[data-check-run]"))]).toEqual(["The list could not load (500: boom).", "Run again"]);
  });
});

describe("one run at a time", () => {
  it("starts no second run while one is under way, whoever asks", async () => {
    const { fetcher, bodies } = await checksAt(observer);
    const release = held(fetcher, "/api/review/uncited/write");
    const store = useCheckRuns();
    const first = store.run(DRAFT, ["uncited"]);
    await store.run(DRAFT, ["quotation"]);
    expect(await store.file(DRAFT, "quotation", "POST /api/review/quotation/write", {})).toBeNull();
    expect([store.of(DRAFT).running, store.of(DRAFT).waiting]).toEqual(["uncited", []]);
    release();
    await first;
    expect(bodies("/api/review/quotation/write")).toEqual([]);
  });
});

describe("the page made narrower", () => {
  it("shows the list, and leaves the focus where the person is", async () => {
    await checksAt(observer);
    const elsewhere = document.createElement("input");
    document.body.append(elsewhere);
    elsewhere.focus();
    observer.resize(find("[data-checks]"), 400);
    await shown();
    expect([open(), document.activeElement === elsewhere]).toEqual([null, true]);
  });
});
