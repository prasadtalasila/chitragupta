import { flushPromises } from "@vue/test-utils";
import { vi } from "vitest";
import { computed, h, nextTick, provide, ref } from "vue";

import * as client from "@/api/client";
import type { PaperPayload } from "@/api/generated/api/paper";
import { OUTLINE, type Outline } from "@/outline/useOutline";
import PaperReader from "@/paper/PaperReader.vue";

import { mountWithApp, stubResizeObserver } from "./helpers";

export const OVERVIEW = "sample_dt_overview_2024";
export const FACTORY = "sample_dt_factory_2022";
export const INTEROP = "sample_std_interop_2021";
export const SYNC = "sample_dt_sync_2023";

export const PAPERS: Record<string, PaperPayload> = {
  [OVERVIEW]: {
    citekey: OVERVIEW,
    title: "Digital Twins: Definitions, Distinctions, and a Short Taxonomy",
    status: "parsed",
    source: "docling",
    reason: null,
    passages: [
      { page: 1, label: "section_header", text: "Definitions", quotable: true },
      { page: 1, label: "text", text: "A digital twin mirrors a physical asset.", quotable: true },
      { page: 2, label: "table", text: "| kind | scope |\n| - | - |\n| model | asset |", quotable: true },
    ],
  },
  [FACTORY]: {
    citekey: FACTORY,
    title: null,
    status: "parsed",
    source: "pages",
    reason: null,
    passages: ["First page.", "Second page.", "Third page."].map((text, index) => ({
      page: index + 1,
      label: null,
      text,
      quotable: false,
    })),
  },
  [INTEROP]: {
    citekey: INTEROP,
    title: "Interoperability Standards for Industrial Asset Models: a Field Guide",
    status: "parse_failed",
    source: null,
    reason: "status is parse_failed -- no current parsed text",
    passages: [],
  },
};

export const scroll = { to: vi.fn() };

export function paperRead(path: string): boolean {
  return path.startsWith("/api/paper") || path.startsWith("/api/draft/figures") || path.startsWith("/api/corpus/pdf");
}

export function served(path: string) {
  const citekey = new URL(path, "http://x").searchParams.get("citekey") ?? "";
  if (path.startsWith("/api/draft/figures")) {
    const index = { verb: "draft figures", command: "c", version: "1", notes: [], citekey, figures: [], reason: null, draft: null, section: null, unmatched: [] };
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(index) });
  }
  if (path.startsWith("/api/corpus/pdf")) {
    const info = { verb: "corpus pdf", command: "c", version: "1", notes: [], citekey, path: "/p.pdf", reason: null, changed: false, stamp: "1-1" };
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(info) });
  }
  const body = PAPERS[citekey] ?? { refusal: { reason: "not_found", message: `${citekey} is not in the corpus`, exit_code: 1 } };
  return Promise.resolve({ ok: citekey in PAPERS, status: citekey in PAPERS ? 200 : 404, json: () => Promise.resolve(body) });
}

export async function settle() {
  await flushPromises();
  await nextTick();
  await flushPromises();
}

export const SECTION = "2. Keeping the twin true";

export function outlineStub(fields: Partial<Outline> = {}): Outline {
  return {
    draft: ref("content/drafts/survey.md"),
    payload: ref(null),
    absent: ref(false),
    headings: ref(0),
    problem: ref(null),
    section: computed(() => SECTION),
    dirty: ref(false),
    busy: ref(false),
    written: ref(0),
    discarded: ref(0),
    why: computed(() => null),
    setSection: vi.fn(),
    setDirty: vi.fn(),
    reload: vi.fn(),
    wrote: vi.fn(),
    pick: vi.fn(),
    addQuery: vi.fn(),
    discard: vi.fn(),
    ...fields,
  };
}

export async function reader(citekey = OVERVIEW, outline: Outline | null = outlineStub()) {
  const key = ref(citekey);
  const loaded = vi.fn();
  const exposed = ref<InstanceType<typeof PaperReader> | null>(null);
  const mounted = await mountWithApp({
    setup: () => {
      if (outline) provide(OUTLINE, outline);
      return () => h(PaperReader, { citekey: key.value, onLoaded: loaded, ref: exposed });
    },
  });
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, key, loaded, exposed };
}

export function articles(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>("article[data-passage]")];
}

export function text(): string {
  return document.body.textContent?.replace(/\s+/g, " ") ?? "";
}

export function key(target: Element, init: KeyboardEventInit): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

export function pickButtons(): HTMLButtonElement[] {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].filter((b) => /^Pick( → .+)?$/.test(b.textContent?.trim() ?? ""));
}

export function stubPage() {
  stubResizeObserver();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  scroll.to = vi.fn();
  HTMLElement.prototype.scrollTo = scroll.to as never;
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({
    width: 800,
    height: 600,
    top: 0,
    left: 0,
    right: 800,
    bottom: 600,
    x: 0,
    y: 0,
    toJSON: () => ({}),
  });
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(600);
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(800);
  vi.stubGlobal("fetch", vi.fn(served));
}

