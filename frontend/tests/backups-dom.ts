import { expect, vi } from "vitest";
import { nextTick } from "vue";

import type { BackupEntry, DossierBackupsPayload } from "@/api/generated/draft/dossier/backups";

import type { stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import type { StepsPlan } from "./steps-data";
import { stepsAt } from "./steps-dom";
import { HISTORY, versions } from "./versions-data";

export const NAME = "dt-overview/survey";
export const RESTORE = "/api/draft/dossier/restore/force";
export const EXPORT = "/api/draft/dossier/export";
export const LISTED = "/api/draft/dossier/backups?";
export const UPLOAD = "/api/draft/dossier/backups/upload?";

export function backup(archive: string, fields: Partial<BackupEntry> = {}): BackupEntry {
  return { archive, size: 2048, made_at: "2026-12-26T11:30:00", drafts: [NAME], version: null, holds: "the draft and all its versions", problem: null, ...fields };
}

export const WHOLE = backup("drafts-survey-2026-12-26.tar.gz");
export const ONE = backup("drafts-survey-v001-2026-12-26.tar.gz", { made_at: "2026-12-26T11:32:00", version: "001", holds: "version 001 only" });
export const DAMAGED = backup("drafts-cut.tar.gz", { drafts: [], holds: "", problem: "It cannot be read: Compressed file ended before the end-of-stream marker was reached" });
export const MADE = backup("drafts-made.tar.gz");

export function backups(entries: BackupEntry[] = [WHOLE, ONE], name: string | null = NAME): DossierBackupsPayload {
  return { verb: "draft dossier backups", command: "c", version: "9", name, backups: entries, notes: [] };
}

export const refusal = (message: string, status = 422, reason = "refused") => ({ status, body: { refusal: { reason, message, exit_code: 1 } } });

export const find = <T extends HTMLElement = HTMLButtonElement>(selector: string) => document.querySelector<T>(selector)!;
export const files = () => [...document.querySelectorAll<HTMLElement>("[data-backup]")];
export const cells = () => files().map((row) => [...row.querySelectorAll("td")].map((cell) => cell.textContent!.replace(/\s+/g, " ").trim()));
export const fresh = () => files().filter((row) => row.hasAttribute("data-new")).map((row) => row.dataset.backup);
export const alerts = () => [...document.querySelectorAll('[role="alert"]')].map((found) => found.textContent);
export const inRow = (archive: string, button: "download" | "restore") => find(`[data-backup="${archive}"] [data-backup-${button}]`);

export async function at(observer: ReturnType<typeof stubResizeObserver>, plan: StepsPlan = {}) {
  Object.assign(plan, { versions: plan.versions ?? versions(HISTORY), backups: plan.backups ?? backups() });
  const found = await stepsAt(observer, 1440, plan, "?step=versions");
  const sent = (part: string) => (found.fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([path]) => path.startsWith(part));
  const bodies = (path: string) => sent(path).map(([, init]) => JSON.parse(String(init.body)));
  return { ...found, plan, sent, bodies };
}

export function press(button: HTMLButtonElement): void {
  button.focus();
  button.click();
}

export async function idle(): Promise<void> {
  await nextTick();
  await vi.waitFor(() => expect(find("[data-versions]").hasAttribute("aria-busy")).toBe(false));
  await settle();
}

export async function asked(): Promise<void> {
  await vi.waitFor(() => expect(find("[data-confirm-go]:not([disabled])")).not.toBeNull(), { timeout: 2000 });
}

export async function confirmed(): Promise<void> {
  await asked();
  find("[data-confirm-go]").click();
  await settle();
}

export async function dialog(button: HTMLButtonElement): Promise<void> {
  press(button);
  await vi.waitFor(() => expect(find("[data-restore-file]")).not.toBeNull());
  await settle();
}

export const sending = () => find("[data-restore-send]");
export const chosen = () => find<HTMLElement>("[data-restore-file] [role=status]").textContent!.trim();

export async function choose(...picked: File[]): Promise<void> {
  const box = find<HTMLInputElement>("[data-restore-file] input[type=file]");
  Object.defineProperty(box, "files", { value: picked, configurable: true });
  box.dispatchEvent(new Event("change"));
  await settle();
}

export async function drop(picked: File[], folder = false): Promise<Event> {
  const event = new Event("drop", { bubbles: true, cancelable: true });
  const items = picked.map(() => ({ webkitGetAsEntry: () => ({ isDirectory: folder }) }));
  Object.assign(event, { dataTransfer: { files: picked, items } });
  find("[data-restore-file] [data-restore-drop]").dispatchEvent(event);
  await settle();
  return event;
}

export const SENT = new File(["x"], "My backup.tar.gz");
