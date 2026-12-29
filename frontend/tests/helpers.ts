import { mount } from "@vue/test-utils";
import { createPinia, getActivePinia, setActivePinia } from "pinia";
import { expect, vi } from "vitest";
import { type Component, h } from "vue";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { TooltipProvider } from "@/components/ui/tooltip";
import { createAppRouter } from "@/router";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";

interface Observed {
  callback: ResizeObserverCallback;
  targets: Element[];
}

export function stubResizeObserver() {
  const observers: Observed[] = [];
  class FakeResizeObserver {
    readonly observed: Observed;
    constructor(callback: ResizeObserverCallback) {
      this.observed = { callback, targets: [] };
      observers.push(this.observed);
    }
    observe(target: Element) {
      this.observed.targets.push(target);
    }
    unobserve() {}
    disconnect() {
      this.observed.targets = [];
    }
  }
  vi.stubGlobal("ResizeObserver", FakeResizeObserver);
  return {
    resize(target: Element, width: number, height = 800) {
      for (const observed of observers.filter((o) => o.targets.includes(target))) {
        const entry = { target, contentRect: { width, height } } as unknown as ResizeObserverEntry;
        observed.callback([entry], observed as unknown as ResizeObserver);
      }
    },
  };
}

export function systemTheme(dark: boolean) {
  const listeners: ((event: MediaQueryListEvent) => void)[] = [];
  vi.stubGlobal("matchMedia", (media: string) => ({
    media,
    matches: media.includes("dark") && dark,
    addEventListener: (_: string, listener: (event: MediaQueryListEvent) => void) => listeners.push(listener),
  }));
  return {
    change(matches: boolean) {
      for (const listener of listeners) listener({ matches } as MediaQueryListEvent);
    },
  };
}

// A person's act whose answer the page shows itself never opens the console.
export function expectFolded(): void {
  if (getActivePinia()) expect(useLayoutStore().consoleShown).toBe(false);
}

const mounted: { unmount(): void }[] = [];

export function holdGlides(): void {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "requestAnimationFrame", "cancelAnimationFrame", "performance"] });
}

export function unmountAll() {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
}

// The draft screen's Outline step, where the Corpus list, the Paper pane and the Agent sit side by side.
export const OUTLINE = "/drafts/notes?step=outline";

export const KNOWN_DRAFTS = ["notes", "survey", "dt-overview/survey", "dt-overview/other", "twin-basics/ch-staleness", "fresh/notes"];

export function dossierEntry(name: string, fields: Partial<DossierEntry> = {}): DossierEntry {
  return { name, draft_missing: false, draft: `content/drafts/${name}.md`, genre: "survey", modified: null, folders: name.split("/").slice(0, -1), title: null, style: null, ...fields };
}

export async function mountWithApp(component: Component, props: Record<string, unknown> = {}, at = OUTLINE) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createAppRouter();
  if (at.startsWith("/drafts/")) useLandingStore().$patch({ dossiers: KNOWN_DRAFTS.map((name) => dossierEntry(name)), listed: "ready" });
  await router.push(at);
  await router.isReady();
  const wrapper = mount(
    { render: () => h(TooltipProvider, () => h(component, props)) },
    { attachTo: document.body, global: { plugins: [pinia, router] } },
  );
  mounted.push(wrapper);
  return { wrapper, router, pinia };
}

export function eventStream(chunks: string[], failAfter = false) {
  const encoder = new TextEncoder();
  const left = [...chunks];
  return new ReadableStream<Uint8Array>({
    pull(controller) {
      const chunk = left.shift();
      if (chunk !== undefined) controller.enqueue(encoder.encode(chunk));
      else if (failAfter) controller.error(new TypeError("network"));
      else controller.close();
    },
  });
}

export function sse(event: { kind: string; seq: number }): string {
  return `id: ${event.seq}\nevent: ${event.kind}\ndata: ${JSON.stringify(event)}\n\n`;
}

export function stubIntersectionObserver() {
  const callbacks: IntersectionObserverCallback[] = [];
  class FakeIntersectionObserver {
    constructor(callback: IntersectionObserverCallback) {
      callbacks.push(callback);
    }
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  vi.stubGlobal("IntersectionObserver", FakeIntersectionObserver);
  return {
    report(isIntersecting: boolean) {
      for (const callback of callbacks) callback([{ isIntersecting } as IntersectionObserverEntry], {} as IntersectionObserver);
    },
    reportNothing() {
      for (const callback of callbacks) callback([], {} as IntersectionObserver);
    },
  };
}
