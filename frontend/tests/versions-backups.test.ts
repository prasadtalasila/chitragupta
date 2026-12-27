import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { alerts, at, backups, cells, confirmed, DAMAGED, EXPORT, files, find, fresh, idle, inRow, LISTED, MADE, NAME, ONE, press, refusal, WHOLE } from "./backups-dom";
import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { EXPORTED, ROLLED } from "./steps-data";
import { calls } from "./steps-dom";
import { held } from "./versions-diff-dom";

let observer: ReturnType<typeof stubResizeObserver>;
const scrolled = vi.fn();
const ROLLBACK = "/api/draft/dossier/rollback/force";

beforeEach(() => {
  observer = stubLanding();
  scrolled.mockClear();
  Element.prototype.scrollIntoView = scrolled;
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  unmountAll();
});

const section = () => find<HTMLElement>("[data-backups]");
const row = (version = "001") => find(`[data-version="${version}"] [data-version-backup]`);
const everything = () => find("[data-backup-everything]");

describe("the backup files on the Versions step", () => {
  it("lists each backup with what it holds, Download and Restore", async () => {
    const { sent } = await at(observer);
    expect(section().querySelector("h3")!.textContent).toBe("Backup files");
    expect(section().textContent).toContain("Copies you can keep somewhere else");
    expect(cells()).toEqual([
      [WHOLE.archive, "26 Dec 2026 11:30", "the draft and all its versions", "DownloadRestore…"],
      [ONE.archive, "26 Dec 2026 11:32", "version 001 only", "DownloadRestore…"],
    ]);
    expect(sent(LISTED).map(([path]) => path)).toEqual([`${LISTED}draft=content%2Fdrafts%2Fdt-overview%2Fsurvey.md`]);
  });

  it("lets a file's name wrap after a hyphen or before its ending, and nowhere else it fits", async () => {
    await at(observer);
    const cell = files()[0]!.querySelector("td")!;
    const parts = cell.innerHTML.replace(/<!--.*?-->/g, "").split("<wbr>");
    expect(parts).toEqual(["drafts-", "survey-", "2026-", "12-", "26", ".tar.gz"]);
    expect(cell.className).toContain("wrap-anywhere");
    expect(cell.className).not.toContain("break-all");
  });

  it("says when there is none", async () => {
    await at(observer, { backups: backups([]) });
    expect(section().textContent).toContain("No backup files yet.");
    expect(section().querySelector("table")).toBeNull();
  });

  it("shows a damaged backup's reason, and neither Download nor Restore", async () => {
    await at(observer, { backups: backups([DAMAGED, WHOLE]) });
    expect(cells()[0]).toEqual([DAMAGED.archive, "26 Dec 2026 11:30", DAMAGED.problem]);
  });

  it("is there when the versions cannot be read", async () => {
    await at(observer, { versions: 500 });
    expect(files()).toHaveLength(2);
  });

  it("downloads a backup under its own name", async () => {
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: vi.fn(() => "blob:x"), revokeObjectURL: vi.fn() }));
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      expect(this.download).toBe(WHOLE.archive);
    });
    const { sent } = await at(observer, { outputs: { [WHOLE.archive]: "gz" } });
    press(inRow(WHOLE.archive, "download"));
    await idle();
    expect(sent("/api/output?")).toHaveLength(1);
    expect(clicked).toHaveBeenCalledTimes(1);
  });

  it("says why a download failed", async () => {
    const { fetcher } = await at(observer);
    const answered = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((path) => (path.startsWith("/api/output?") ? Promise.reject(new TypeError("network")) : answered(path)));
    press(inRow(WHOLE.archive, "download"));
    await idle();
    expect(alerts()).toEqual(["The server is not answering."]);
    expect(section().querySelector('[role="alert"]')).not.toBeNull();
    expect(scrolled.mock.contexts.map((found) => (found as HTMLElement).textContent)).toEqual(["The server is not answering."]);
    expect(useShellStore().said).toBe("");
  });

  it("leaves a rollback's words above the versions when a download fails after it", async () => {
    await at(observer, { outputs: {}, writes: { [ROLLBACK]: { status: 200, body: { ...ROLLED, payload: { ...ROLLED.payload, notes: ["One file is missing."] } } } } });
    press(find('[data-version="001"] [data-version-rollback]'));
    await confirmed();
    await idle();
    expect(section().contains(find("[data-versions-done]"))).toBe(false);
    press(inRow(WHOLE.archive, "download"));
    await settle();
    expect(document.querySelectorAll("[data-versions-done]")).toHaveLength(1);
    expect(section().contains(find("[data-versions-done]"))).toBe(false);
  });
});

describe("backing up", () => {
  it("backs up a version from its row and shades the new file", async () => {
    const { plan, fetcher, bodies } = await at(observer);
    const release = held(fetcher, EXPORT);
    press(row());
    await settle();
    expect(row().textContent).toBe("Backing up…");
    expect(useShellStore().said).toBe("Backing up…");
    expect(row().getAttribute("aria-disabled")).toBe("true");
    expect(everything().disabled).toBe(true);
    plan.backups = backups([MADE, WHOLE, ONE]);
    release();
    await idle();
    await vi.waitFor(() => expect(fresh()).toEqual([MADE.archive]));
    expect(bodies(EXPORT)).toEqual([{ names: [NAME], at: "001" }]);
    expect(find("[data-backup][data-new] td").textContent).toBe(`${MADE.archive}, new`);
    await vi.waitFor(() => expect(scrolled).toHaveBeenCalledWith({ block: "nearest" }));
    expect(row().textContent).toBe("Back up…");
    expect(document.activeElement).toBe(row());
    expect(useShellStore().said).toBe("Done: Back up");
    expect(useConsoleStore().last?.command).toBe(EXPORTED.command);
    expect(calls(fetcher, "/api/confirm")).toBe(0);
    expectFolded();
  });

  it("has no Back up on a version with no dossier copy", async () => {
    await at(observer);
    expect(row("006-plain")).toBeNull();
    expect(document.querySelectorAll("[data-version-backup]")).toHaveLength(5);
  });

  it.each([false, true])("backs up everything, with the PDFs only when ticked: %s", async (ticked) => {
    const { bodies } = await at(observer);
    press(everything());
    await settle();
    expect(document.activeElement).toBe(find("[data-everything-cancel]"));
    if (ticked) find("[data-everything] input").click();
    await settle();
    find("[data-everything-go]").click();
    await idle();
    expect(bodies(EXPORT)).toEqual([{ names: [NAME], ...(ticked && { with_rendered: true }) }]);
    expect(document.activeElement).toBe(everything());
  });

  it("backs up nothing when the person cancels, and starts unticked the next time", async () => {
    const { sent } = await at(observer);
    press(everything());
    await settle();
    find("[data-everything] input").click();
    find("[data-everything-cancel]").click();
    await settle();
    expect(document.activeElement).toBe(everything());
    press(everything());
    await settle();
    expect(find<HTMLInputElement>("[data-everything] input").checked).toBe(false);
    expect(sent(EXPORT)).toHaveLength(0);
  });

  it("shows what the core added, and why a backup was refused", async () => {
    const note = "[warning] The journal was left out.";
    const { plan } = await at(observer, { writes: { [EXPORT]: { status: 200, body: { ...EXPORTED, notes: [note] } } } });
    press(row());
    await idle();
    expect([...document.querySelectorAll("[data-versions-done] p")].map((found) => found.textContent)).toEqual(["Done: Back up", note]);
    expect(section().contains(find("[data-versions-done]"))).toBe(true);
    expect(find("[data-versions-done]").closest("[role=status], [role=alert], [aria-live]")).toBeNull();
    expect(useShellStore().said).toBe(`Done: Back up. ${note}`);
    plan.writes = { [EXPORT]: refusal("No space left on device.") };
    press(row());
    await idle();
    expect(alerts()).toEqual(["No space left on device."]);
    expect(section().querySelector('[role="alert"]')).not.toBeNull();
    expect(find("[data-versions-done]")).toBeNull();
  });

  it("waits for the draft's name, which the list gives", async () => {
    await at(observer, { backups: "never" });
    expect([row().disabled, everything().disabled]).toEqual([true, true]);
    expect(section().textContent).toContain("Reading the backup files…");
    expect(find("[data-backup-restore-file]").disabled).toBe(false);
  });
});

describe("a list the slow lane refuses", () => {
  const BUSY = refusal("The same command is already running or waiting.", 503, "conflict");

  function answering(fetcher: Awaited<ReturnType<typeof at>>["fetcher"], ...refused: { status: number; body: unknown }[]) {
    const answered = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((path) => {
      const next = path.startsWith(LISTED) ? refused.shift() : undefined;
      return next ? Promise.resolve(new Response(JSON.stringify(next.body), { status: next.status })) : answered(path);
    });
  }

  async function readAgain(count: number) {
    const found = await at(observer, { backups: backups([WHOLE]) });
    answering(found.fetcher, ...Array.from({ length: count }, () => BUSY));
    found.plan.backups = backups([MADE, WHOLE]);
    vi.useFakeTimers({ toFake: ["setTimeout"] });
    press(row());
    await vi.waitFor(() => expect(found.sent(LISTED)).toHaveLength(2));
    return found;
  }

  it("is read again after a wait, with nothing alarming shown", async () => {
    const { sent } = await readAgain(1);
    expect(alerts()).toEqual([]);
    await vi.advanceTimersByTimeAsync(1000);
    await vi.waitFor(() => expect(fresh()).toEqual([MADE.archive]));
    expect(sent(LISTED)).toHaveLength(3);
  });

  it("is given up in the server's words after a few tries, and read again when asked", async () => {
    const { sent } = await readAgain(5);
    await vi.advanceTimersByTimeAsync(20_000);
    await vi.waitFor(() => expect(alerts()).toEqual([BUSY.body.refusal.message]));
    expect(sent(LISTED)).toHaveLength(6);
    expect(cells()).toHaveLength(1);
    find("[data-backups-again]").click();
    await vi.waitFor(() => expect(fresh()).toEqual([MADE.archive]));
    expect(alerts()).toEqual([]);
  });

  it("is not read again once the person has left the step", async () => {
    const { sent, router } = await readAgain(5);
    await router.push({ query: { step: "tokens" } });
    await vi.advanceTimersByTimeAsync(20_000);
    expect(sent(LISTED)).toHaveLength(2);
  });

  it("is not read at all when a backup ends after the person has left the step", async () => {
    const { fetcher, router, sent } = await at(observer);
    answering(fetcher, BUSY, BUSY);
    const release = held(fetcher, EXPORT);
    press(row());
    await settle();
    await router.push({ query: { step: "tokens" } });
    await settle();
    release();
    await vi.waitFor(() => expect(useShellStore().said).toBe("Done: Back up"));
    await settle();
    expect(sent(LISTED)).toHaveLength(1);
  });

  it("shows the answer to the last read, whichever comes last", async () => {
    const { fetcher, plan, sent } = await at(observer, { backups: backups([WHOLE]) });
    const answered = fetcher.getMockImplementation()!;
    const waiting: (() => void)[] = [];
    fetcher.mockImplementation((path) => (path.startsWith(LISTED) ? new Promise<void>((free) => waiting.push(free)).then(() => answered(path)) : answered(path)));
    press(row());
    await idle();
    press(row());
    await idle();
    expect(sent(LISTED)).toHaveLength(3);
    plan.backups = backups([MADE, WHOLE]);
    waiting[1]!();
    await vi.waitFor(() => expect(fresh()).toEqual([MADE.archive]));
    plan.backups = backups([]);
    waiting[0]!();
    await settle();
    expect(fresh()).toEqual([MADE.archive]);
  });

  it("shows any other refusal at once", async () => {
    await at(observer, { backups: 500 });
    expect(alerts()).toEqual(["The list could not load (500: boom)."]);
  });
});
