import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { vi } from "vitest";
import { type Component, h, nextTick } from "vue";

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
    resize(target: Element, width: number) {
      for (const observed of observers.filter((o) => o.targets.includes(target))) {
        const entry = { target, contentRect: { width, height: 800 } } as unknown as ResizeObserverEntry;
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

export async function mountWithApp(component: Component, props: Record<string, unknown> = {}, at = "/workspace") {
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

export async function pointerDrag(name: string, farId: string, before: number, after: number, onMid?: () => void): Promise<void> {
  const target = document.querySelector(`[aria-label="${name}"]`) as HTMLElement;
  const widths = new Map<Element | null, number>([[document.getElementById(farId), before]]);
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    if (this.hasAttribute("data-resize-handle")) {
      const left = this === target ? 0 : 5000;
      return { left, right: left + 1, top: 0, bottom: 800, width: 1, height: 800 } as DOMRect;
    }
    const width = widths.get(this) ?? 1440;
    return { left: 0, right: width, top: 0, bottom: 800, width, height: 800 } as DOMRect;
  });
  document.body.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, clientX: 0, clientY: 100 }));
  widths.set(document.getElementById(farId), after);
  onMid?.();
  window.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}
