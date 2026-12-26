import { vi } from "vitest";

import * as client from "@/api/client";
import * as commands from "@/api/commands";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";

import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./paper-dom";

export const DOCTOR = { verb: "doctor", command: "python -m chitragupta.doctor --json", version: "9.0.0", notes: [], checks: [] };

let observer: ReturnType<typeof stubResizeObserver>;

export function prepare(): void {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "9.0.0", min_passage_chars: 0 });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1200, height: 600, top: 0, bottom: 600 } as DOMRect);
  vi.mocked(commands.getView).mockResolvedValue(DOCTOR);
}

export async function rested(): Promise<void> {
  await vi.advanceTimersByTimeAsync(DELAY);
  await vi.dynamicImportSettled();
  await settle();
}

export async function corpusAt(at: string, width = 1440) {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await rested();
  return mounted;
}
