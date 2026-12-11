import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useLandingStore } from "@/stores/landing";

import { withToken } from "./agent-server";
import { answer, FACTORY, INTEROP, ledgerAnswer, SYNC } from "./corpus-data";
import { dossierEntry, mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { dossierList } from "./runs-data";

const DRAFT = "content/drafts/dt-overview/survey.md";
const KEY = "dt-overview/survey";
const AT = `/drafts/${KEY}/-/dossier`;
const NAMES = ["evidence.md", "rejected.md", "retrieval.md"];
const TEXTS: Record<string, string> = {
  "rejected.md": ["# Rejected", "", "| Citekey | Reason |", "| --- | --- |", `| ${INTEROP} | off topic |`, `| ${SYNC} | dated |`].join("\n"),
  "retrieval.md": ["# Retrieval", "", "## Query: staleness", "", `- ${FACTORY} 0.8`, `- ${SYNC} 0.9`, "", `Again ${SYNC}.`].join("\n"),
};

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  withToken();
  observer = stubResizeObserver();
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
      if (path.startsWith("/api/draft/dossier/list")) return answer({ ...dossierList([KEY]), dossiers: [dossierEntry(KEY, { title: "A survey of twins", genre: "survey" })] });
      if (path.startsWith("/api/draft/dossier/files?")) return answer({ draft: DRAFT, dossier: "content/dossiers/dt-overview/survey", files: NAMES.map((name) => ({ name, editable: false, modified: "2026-12-01T00:00:00Z" })) });
      if (path.startsWith("/api/draft/dossier/file?")) {
        const name = new URL(path, "http://x").searchParams.get("name")!;
        return answer({ draft: DRAFT, name, text: TEXTS[name] ?? `# ${name}\n`, expect: "e".repeat(64), editable: false });
      }
      return new Promise(() => undefined);
    }),
  );
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function dossierAt(at: string) {
  await mountWithApp(AppShell, {}, at);
  await useLandingStore().list();
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  for (let round = 0; round < 4; round += 1) {
    await vi.dynamicImportSettled();
    await settle();
  }
}

function target(): HTMLElement | null {
  return document.querySelector<HTMLElement>("[data-read] [data-target]");
}

describe("the dossier page at a link from Usage", () => {
  it("marks the rejected table's row at the line", async () => {
    await dossierAt(`${AT}/rejected.md?line=5&key=${INTEROP}`);
    await vi.waitFor(() => expect(target()).not.toBeNull());
    expect(target()!.tagName).toBe("TR");
    expect(target()!.dataset.line).toBe("5");
    expect(target()!.textContent).toContain(INTEROP);
  });

  it("goes to the first block naming the key when no line is given", async () => {
    await dossierAt(`${AT}/retrieval.md?key=${SYNC}`);
    await vi.waitFor(() => expect(target()).not.toBeNull());
    expect(target()!.tagName).toBe("LI");
    expect(target()!.textContent).toBe(`${SYNC} 0.9`);
  });

  it("marks nothing without a key", async () => {
    await dossierAt(`${AT}/rejected.md?line=5`);
    await vi.waitFor(() => expect(document.querySelector("[data-read] table")).not.toBeNull());
    expect(target()).toBeNull();
  });
});
