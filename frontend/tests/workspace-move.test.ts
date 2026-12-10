import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { buffers } from "@/editor/buffers";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding, text } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  buffers.clear();
});

afterEach(unmountAll);

describe("moving the workspace to another draft", () => {
  it("opens the other draft's own text in Edit, keeps the first draft's unsaved text under its own name, and saves to the draft shown", async () => {
    const OTHER = "content/drafts/dt-overview/other.md";
    const { fetcher, router } = await stepsAt(observer, 1440, {}, "?mode=edit");
    const served = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((path: string, init?: RequestInit) => {
      if (path.startsWith("/api/draft/text?") && path.includes(encodeURIComponent(OTHER))) return answer({ draft: OTHER, text: "# Other\n", expect: "o".repeat(64) });
      return (served as (path: string, init?: RequestInit) => Promise<Response>)(path, init);
    });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    const first = EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
    first.dispatch({ changes: { from: 0, insert: "Mine. " } });
    await router.push("/drafts/dt-overview/other?mode=edit");
    await vi.dynamicImportSettled();
    await settle();
    await vi.waitFor(() => expect(EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)?.state.doc.toString()).toBe("# Other\n"));
    expect(text()).toContain("Saved on disk");
    expect(buffers.get(`${DRAFT}\n`)?.text).toBe("Mine. # Twins\n");
    expect(buffers.has(`${OTHER}\n`)).toBe(false);
    (document.querySelector("[data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/text") - calls(fetcher, "/api/draft/text?")).toBe(1));
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/draft/text")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toMatchObject({ draft: OTHER, text: "# Other\n", expect: "o".repeat(64) });
    await router.back();
    await vi.dynamicImportSettled();
    await settle();
    await vi.waitFor(() => expect(EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)?.state.doc.toString()).toBe("Mine. # Twins\n"));
    expect(text()).toContain("Unsaved changes");
  });
});
