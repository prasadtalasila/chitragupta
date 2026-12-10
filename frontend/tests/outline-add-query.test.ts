import { describe, expect, it, vi } from "vitest";
import { computed, ref } from "vue";

import RetrievalList from "@/outline/RetrievalList.vue";
import { UNSAVED } from "@/outline/useOutline";
import { useConsoleStore } from "@/stores/console";

import { answer } from "./corpus-data";
import { mountWithApp } from "./helpers";
import { searched, typeQuery } from "./outline-dom";
import { asked, FIRST, outlineServer, sent, SURVEY } from "./outline-data";
import { outlineStub, settle } from "./paper-dom";

describe("Add to a section's queries", () => {
  function addButton(): HTMLButtonElement | null {
    return document.querySelector<HTMLButtonElement>("[data-add-query]");
  }

  function dialog(): HTMLElement | null {
    return document.querySelector<HTMLElement>("[data-confirm-query]");
  }

  async function asking(): Promise<void> {
    addButton()!.click();
    await settle();
    await vi.waitFor(() => expect(dialog()).not.toBeNull());
  }

  it("asks first, then writes the query into the section's queries in outline.md and reads the outline again", async () => {
    const fetcher = outlineServer();
    await searched();
    typeQuery("  asset   models ");
    await settle();
    expect(addButton()!.textContent).toBe(`Add to ${FIRST}'s queries`);
    await asking();
    expect(dialog()!.textContent).toContain(`Add 'asset models' to ${FIRST}'s queries in outline.md?`);
    dialog()!.querySelector<HTMLButtonElement>("[data-confirm-cancel]")!.click();
    await vi.waitFor(() => expect(dialog()).toBeNull());
    expect(sent(fetcher, "/api/draft/dossier/file")).toHaveLength(0);
    await asking();
    const outlines = asked(fetcher, "/api/draft/dossier/outline").length;
    dialog()!.querySelector<HTMLButtonElement>("[data-confirm-add]")!.click();
    await vi.waitFor(() => expect(dialog()).toBeNull());
    expect(sent(fetcher, "/api/draft/dossier/file")[0]).toEqual({
      draft: SURVEY,
      name: "outline.md",
      text: `# Survey\n\n## ${FIRST}\n\nqueries:\n- asset models\n`,
      expect: "e".repeat(64),
    });
    expect(asked(fetcher, "/api/draft/dossier/outline").length).toBe(outlines + 1);
    expect(useConsoleStore().last).toMatchObject({ title: `webapp: add a query to ${FIRST}`, text: "- asset models", failed: false });
    expect(document.querySelector<HTMLInputElement>("#retrieval-query")!.value).toBe("  asset   models ");
  });

  it("keeps the dialog open with a refusal, logs it, and says a section the file no longer has", async () => {
    const MOVED = "outline.md changed on disk since you opened it, perhaps by the agent or in a terminal.";
    let file: () => Promise<unknown> = () => answer({ draft: SURVEY, name: "outline.md", text: `## ${FIRST}\n`, expect: "e".repeat(64), editable: true });
    outlineServer({ file: () => file(), save: () => answer({ refusal: { reason: "conflict", message: MOVED, exit_code: 1 } }, 409) });
    await searched();
    typeQuery("asset models");
    await settle();
    await asking();
    dialog()!.querySelector<HTMLButtonElement>("[data-confirm-add]")!.click();
    await vi.waitFor(() => expect(dialog()!.querySelector('[role="alert"]')?.textContent).toBe(MOVED));
    expect(useConsoleStore().last).toMatchObject({ title: `webapp: add a query to ${FIRST}`, text: MOVED, failed: true });
    file = () => answer({ draft: SURVEY, name: "outline.md", text: "## Elsewhere\n", expect: "e".repeat(64), editable: true });
    dialog()!.querySelector<HTMLButtonElement>("[data-confirm-add]")!.click();
    await vi.waitFor(() => expect(dialog()!.querySelector('[role="alert"]')?.textContent).toBe(`outline.md has no section ${FIRST} any more.`));
    dialog()!.querySelector<HTMLButtonElement>("[data-confirm-cancel]")!.click();
    await vi.waitFor(() => expect(dialog()).toBeNull());
    await asking();
    expect(dialog()!.querySelector('[role="alert"]')).toBeNull();
  });

  it("keeps a query typed before the outline arrives, and offers to add it", async () => {
    const arrived = ref<string | null>(null);
    await mountWithApp(RetrievalList, { outline: outlineStub({ section: computed(() => arrived.value) }) });
    typeQuery("asset models");
    await settle();
    arrived.value = FIRST;
    await settle();
    expect(document.querySelector<HTMLInputElement>("#retrieval-query")!.value).toBe("asset models");
    expect(addButton()!.textContent).toBe(`Add to ${FIRST}'s queries`);
  });

  it("is unavailable, with why, while the outline has unsaved edits", async () => {
    await mountWithApp(RetrievalList, { outline: outlineStub({ dirty: ref(true) }) });
    typeQuery("asset models");
    await settle();
    expect(addButton()!.getAttribute("aria-disabled")).toBe("true");
    addButton()!.focus();
    await vi.waitFor(() => expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(UNSAVED));
    addButton()!.click();
    await settle();
    expect(dialog()).toBeNull();
  });

  it("offers to discard the outline's unsaved edits beside why, and does it only after asking", async () => {
    const outline = outlineStub({ dirty: ref(true), discard: vi.fn() });
    await mountWithApp(RetrievalList, { outline });
    typeQuery("asset models");
    await settle();
    const unsaved = document.querySelector<HTMLElement>("[data-retrieval] [data-outline-unsaved]")!;
    expect(unsaved.textContent).toContain(UNSAVED);
    expect(unsaved.querySelector("[data-discard]")!.textContent!.trim()).toBe("Discard outline changes");
    unsaved.querySelector<HTMLButtonElement>("[data-discard]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-discard]")?.textContent).toContain("Discard your unsaved changes to outline.md?"));
    document.querySelector<HTMLButtonElement>("[data-discard-cancel]")!.click();
    await settle();
    expect(outline.discard).not.toHaveBeenCalled();
    unsaved.querySelector<HTMLButtonElement>("[data-discard]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-discard-confirm]")).not.toBeNull());
    document.querySelector<HTMLButtonElement>("[data-discard-confirm]")!.click();
    expect(outline.discard).toHaveBeenCalledOnce();
  });
});
