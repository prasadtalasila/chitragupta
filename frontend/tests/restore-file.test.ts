import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick, ref } from "vue";
import { mount } from "@vue/test-utils";

import { adoptToken } from "@/api/client";
import limit from "@/api/generated/webapp/upload-limit.json";
import RestoreFile from "@/versions/RestoreFile.vue";

import { alerts, choose, chosen, drop, find, refusal, SENT, sending, UPLOAD } from "./backups-dom";
import { answer } from "./corpus-data";
import { unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { reasonOf } from "./reasons-dom";

const OTHER = new File(["y"], "other.tar.gz");
const choosing = () => find("[data-restore-choose]");
const cancel = () => find("[data-restore-cancel]");

let wrapper: ReturnType<typeof mount>;
let fetcher: ReturnType<typeof vi.fn>;
const open = ref(false);
const kept = vi.fn();

beforeEach(async () => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
  kept.mockClear();
  open.value = false;
  fetcher = vi.fn(() => answer({ archive: "drafts-my-backup.tar.gz", said: "Kept." }));
  vi.stubGlobal("fetch", fetcher);
  wrapper = mount(
    { components: { RestoreFile }, setup: () => ({ open, kept }), template: '<button data-from @click="open = true">Restore</button><RestoreFile v-model:open="open" draft="content/drafts/a.md" @uploaded="kept" />' },
    { attachTo: document.body },
  );
  find("[data-from]").focus();
  find("[data-from]").click();
  await settle();
});

afterEach(() => {
  wrapper.unmount();
  unmountAll();
});

function held() {
  let signal: AbortSignal | undefined;
  fetcher.mockImplementation((_path: string, init: RequestInit) => {
    signal = init.signal!;
    return new Promise((_done, fail) => signal!.addEventListener("abort", () => fail(new DOMException("left", "AbortError"))));
  });
  return () => signal!;
}

describe("the file a restore starts from", () => {
  it("opens on Choose a file, which opens the browser's own chooser, with nothing to send yet", async () => {
    expect(document.activeElement).toBe(choosing());
    expect([sending().disabled, reasonOf(sending())]).toEqual([true, "Choose a file first."]);
    const clicked = vi.spyOn(HTMLInputElement.prototype, "click").mockImplementation(() => undefined);
    choosing().click();
    expect(clicked).toHaveBeenCalledTimes(1);
    clicked.mockRestore();
  });

  it("takes a file by choosing it, then sends the file itself and hands on the name it was kept under", async () => {
    await choose(SENT);
    expect([chosen(), reasonOf(sending())]).toEqual([SENT.name, null]);
    sending().click();
    await settle();
    const [path, init] = fetcher.mock.calls[0] as [string, RequestInit];
    expect(path).toBe(`${UPLOAD}name=My+backup.tar.gz&draft=content%2Fdrafts%2Fa.md`);
    expect(init.body).toBe(SENT);
    expect(kept.mock.calls).toEqual([["drafts-my-backup.tar.gz", "Kept."]]);
    expect(find("[data-restore-file]")).toBeNull();
    expect(document.activeElement).toBe(find("[data-from]"));
  });

  it("takes a file by dropping it, which never opens it in the browser", async () => {
    const over = new Event("dragover", { bubbles: true, cancelable: true });
    find("[data-restore-drop]").dispatchEvent(over);
    const event = await drop([SENT]);
    expect([over.defaultPrevented, event.defaultPrevented]).toEqual([true, true]);
    expect([chosen(), sending().disabled]).toEqual([SENT.name, false]);
  });

  it("keeps a file dropped beside the dialog from opening in the browser, only while the dialog is open", async () => {
    const beside = () =>
      ["dragover", "drop"].map((name) => {
        const event = new Event(name, { bubbles: true, cancelable: true });
        document.body.dispatchEvent(event);
        return event.defaultPrevented;
      });
    expect(beside()).toEqual([true, true]);
    expect([chosen(), alerts()]).toEqual(["", []]);
    cancel().click();
    await settle();
    expect(beside()).toEqual([false, false]);
    find("[data-from]").click();
    await settle();
    expect(beside()).toEqual([true, true]);
    wrapper.unmount();
    expect(beside()).toEqual([false, false]);
  });

  it.each([
    ["several files", [SENT, OTHER], false, "Drop one file, the backup itself."],
    ["no file", [], false, "Drop one file, the backup itself."],
    ["a folder", [SENT], true, "That is a folder. Drop the backup file itself."],
  ])("refuses %s in words", async (_what, picked, folder, said) => {
    await choose(OTHER);
    await drop(picked, folder);
    expect(alerts()).toEqual([said]);
    expect([chosen(), sending().disabled]).toEqual(["", true]);
    await choose(SENT);
    expect(alerts()).toEqual([]);
  });

  it("refuses a file over the server's limit before sending it, in the server's words", async () => {
    const large = Object.defineProperty(new File(["x"], "large.tar.gz"), "size", { value: limit.bytes + 1 });
    await choose(large);
    expect(alerts()).toEqual([limit.said]);
    expect(sending().disabled).toBe(true);
    await choose(Object.defineProperty(new File(["x"], "just.tar.gz"), "size", { value: limit.bytes }));
    expect(sending().disabled).toBe(false);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("keeps the file it has when the chooser is closed without one", async () => {
    await choose(SENT);
    await choose();
    expect(chosen()).toBe(SENT.name);
  });

  it("shows why a file was refused and lets the person choose another", async () => {
    const said = "This backup does not hold a. It holds: b.";
    const { status, body } = refusal(said);
    fetcher.mockImplementation(() => answer(body, status));
    await choose(SENT);
    sending().click();
    await settle();
    expect(alerts()).toEqual([said]);
    expect(kept).not.toHaveBeenCalled();
    fetcher.mockImplementation(() => answer({ archive: "drafts-other.tar.gz", said: "Kept." }));
    await choose(OTHER);
    expect(alerts()).toEqual([]);
    sending().click();
    await settle();
    expect(kept).toHaveBeenCalledWith("drafts-other.tar.gz", "Kept.");
  });

  it("says it is uploading, sends once, and takes no other file meanwhile", async () => {
    held();
    await choose(SENT);
    sending().focus();
    sending().click();
    await nextTick();
    expect(chosen()).toBe("Uploading…");
    expect([sending().getAttribute("aria-disabled"), choosing().disabled]).toEqual(["true", true]);
    expect(document.activeElement).toBe(sending());
    sending().click();
    await drop([OTHER]);
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(chosen()).toBe("Uploading…");
  });

  it("aborts the upload when the person cancels, and starts afresh the next time", async () => {
    const signal = held();
    await choose(SENT);
    sending().click();
    await settle();
    expect(signal().aborted).toBe(false);
    cancel().click();
    await settle();
    expect(signal().aborted).toBe(true);
    expect(kept).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(find("[data-from]"));
    find("[data-from]").click();
    await settle();
    expect([chosen(), alerts().length, choosing().disabled]).toEqual(["", 0, false]);
  });

  it("aborts the upload when the page is left", async () => {
    const signal = held();
    await choose(SENT);
    sending().click();
    await settle();
    wrapper.unmount();
    expect(signal().aborted).toBe(true);
  });

  it("hands on nothing when the answer comes after the person cancelled", async () => {
    let release: (answered: unknown) => void = () => undefined;
    fetcher.mockImplementation(() => new Promise((done) => (release = done)));
    await choose(SENT);
    sending().click();
    await settle();
    cancel().click();
    await settle();
    release(await answer({ archive: "drafts-late.tar.gz", said: "Kept." }));
    await settle();
    expect(kept).not.toHaveBeenCalled();
  });
});
