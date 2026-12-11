import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, nextTick, ref } from "vue";

import { focusOf } from "@/document/focus";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer, OVERVIEW, SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT } from "./steps-data";

const TEXT = [
  "# Twins",
  "",
  `First [@${SYNC}].`,
  "",
  `Other [@${OVERVIEW}].`,
  "",
  `Second [@${SYNC}; @${OVERVIEW}] and again [@${SYNC}].`,
  "",
  `- a list [@${SYNC}]`,
  "- more",
].join("\n");

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  withToken();
  observer = stubResizeObserver();
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

function serve(text = TEXT) {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text, expect: "e".repeat(64) });
      return new Promise(() => undefined);
    }),
  );
}

async function focused(focus: { line: number | null; key: string }, start: Mode = "read", name: string | null = null) {
  const mode = ref<Mode>(start);
  await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, name, mode: mode.value, focus, onMode: (next: Mode) => (mode.value = next) }) });
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  for (let round = 0; round < 3; round += 1) {
    await vi.dynamicImportSettled();
    await settle();
  }
  await vi.waitFor(() => expect(document.querySelector("[data-read] h1")).not.toBeNull());
  await nextTick();
  await settle();
  return { mode };
}

function bar(): string {
  const steps = document.querySelector("[data-citation-steps]");
  return steps ? [...steps.children].map((child) => child.textContent!.trim()).join(" ") : "";
}

function targeted(): string | undefined {
  return document.querySelector<HTMLElement>("[data-read] [data-target]")?.dataset.line;
}

function press(label: string): void {
  document.querySelector<HTMLButtonElement>(`[data-citation-steps] button[aria-label^="${label}"]`)!.click();
}

describe("focusOf", () => {
  it("reads a citekey and a positive line, and nothing without a key", () => {
    expect(focusOf({ line: "22", key: SYNC })).toEqual({ line: 22, key: SYNC });
    expect(focusOf({ line: "x", key: SYNC })).toEqual({ line: null, key: SYNC });
    expect(focusOf({ line: "0", key: SYNC })).toEqual({ line: null, key: SYNC });
    expect(focusOf({ line: "2.5", key: [SYNC, OVERVIEW] })).toEqual({ line: null, key: SYNC });
    expect(focusOf({ key: SYNC })).toEqual({ line: null, key: SYNC });
    expect(focusOf({ line: "22" })).toBeNull();
    expect(focusOf({ line: "22", key: "" })).toBeNull();
    expect(focusOf({ key: [null] })).toBeNull();
  });
});

describe("the draft document at a citation", () => {
  it("opens in Read, marks the key, and steps through its citing paragraphs", async () => {
    serve();
    const { mode } = await focused({ line: 7, key: SYNC }, "edit");
    expect(mode.value).toBe("read");
    expect(document.querySelectorAll("[data-read] [data-marked]")).toHaveLength(4);
    expect(bar()).toBe("Citation 2 of 3 ▲ ▼");
    expect(targeted()).toBe("7");
    press("Next");
    await nextTick();
    expect(bar()).toBe("Citation 3 of 3 ▲ ▼");
    expect(targeted()).toBe("9");
    expect(document.querySelector<HTMLButtonElement>('[aria-label^="Next"]')!.disabled).toBe(true);
    press("Previous");
    await nextTick();
    press("Previous");
    await nextTick();
    expect(bar()).toBe("Citation 1 of 3 ▲ ▼");
    expect(targeted()).toBe("3");
    expect(document.querySelector<HTMLButtonElement>('[aria-label^="Previous"]')!.disabled).toBe(true);
  });

  it("starts at the first citation without a line, and at the last past every one", async () => {
    serve();
    await focused({ line: null, key: SYNC });
    expect(bar()).toBe("Citation 1 of 3 ▲ ▼");
    expect(targeted()).toBe("3");
    unmountAll();
    serve();
    await focused({ line: 40, key: SYNC });
    expect(bar()).toBe("Citation 3 of 3 ▲ ▼");
  });

  it("says so when the draft does not cite the key, and shows no steps for a dossier file", async () => {
    serve();
    await focused({ line: null, key: "sample_std_interop_2021" });
    expect(document.querySelector("[data-citation-steps]")).toBeNull();
    expect(document.querySelector("[data-not-cited]")?.textContent).toBe("sample_std_interop_2021 is not cited in this draft.");
    unmountAll();
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => {
        if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
        if (path.startsWith("/api/draft/dossier/file?")) return answer({ draft: DRAFT, name: "evidence.md", text: `# Evidence\n\n## ${SYNC}\n`, expect: "e".repeat(64), editable: false });
        return new Promise(() => undefined);
      }),
    );
    await focused({ line: 3, key: SYNC }, "read", "evidence.md");
    expect(document.querySelector("[data-citation-steps]")).toBeNull();
    expect(document.querySelector("[data-not-cited]")).toBeNull();
    expect(targeted()).toBe("3");
  });
});
