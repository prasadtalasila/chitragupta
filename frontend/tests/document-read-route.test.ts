import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import MarkdownRead from "@/document/MarkdownRead.vue";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer, OVERVIEW } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const DRAFT = "content/drafts/dt-overview/survey.md";
const SOURCE = `# Twins\n\nA twin [@${OVERVIEW}].\n\n## Gaps\n\nSee [the gaps](#gaps) and [nowhere](#nowhere).`;

beforeEach(withToken);
afterEach(unmountAll);

async function markdown() {
  vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path))));
  const shown = ref(SOURCE);
  const { router } = await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: DRAFT, text: shown.value, unknown: [] }) });
  await settle();
  return { shown, router, root: document.querySelector<HTMLElement>("[data-read]")! };
}

describe("MarkdownRead's in-draft links and the route", () => {
  it("keeps the route and the hash when a link a redraw replaced is followed, and still follows the redrawn link to its heading", async () => {
    const { root, router, shown } = await markdown();
    const route = router.currentRoute.value.fullPath;
    const hash = window.location.hash;
    const stale = [...root.querySelectorAll<HTMLAnchorElement>("p a")];
    shown.value = `Preface.\n\n${SOURCE}`;
    await settle();
    for (const link of stale) {
      expect(link.isConnected).toBe(false);
      link.click();
      await settle();
      expect([window.location.hash, router.currentRoute.value.fullPath]).toEqual([hash, route]);
    }
    const [gaps, nowhere] = [...root.querySelectorAll<HTMLAnchorElement>("p a")];
    const ignored = new MouseEvent("click", { bubbles: true, cancelable: true });
    nowhere!.dispatchEvent(ignored);
    expect(ignored.defaultPrevented).toBe(true);
    gaps!.click();
    await settle();
    expect(document.activeElement).toBe(root.querySelector("[data-anchor='gaps']"));
    expect(root.isConnected).toBe(true);
    expect([window.location.hash, router.currentRoute.value.fullPath]).toEqual([hash, route]);
    await router.push("/");
    window.history.back();
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe(route));
  });

  it("puts the route back for a bare '#' and a typed fragment as for a link a redraw replaced", async () => {
    const { router } = await markdown();
    const route = router.currentRoute.value.fullPath;
    const hash = window.location.hash;
    for (const href of ["#", "#typed"]) {
      const link = document.createElement("a");
      link.href = href;
      link.click();
      await settle();
      expect([window.location.hash, router.currentRoute.value.fullPath]).toEqual([hash, route]);
    }
  });
});
