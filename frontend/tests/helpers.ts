import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { vi } from "vitest";
import { type Component, h } from "vue";

import { TooltipProvider } from "@/components/ui/tooltip";
import { createAppRouter } from "@/router";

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

const mounted: { unmount(): void }[] = [];

export function unmountAll() {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
  document.body.innerHTML = "";
}

// The draft screen's Outline step, where the Corpus list, the Paper pane and the Agent sit side by side.
export const OUTLINE = "/draft/content/drafts/notes.md?step=outline";

export async function mountWithApp(component: Component, props: Record<string, unknown> = {}, at = OUTLINE) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createAppRouter();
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
