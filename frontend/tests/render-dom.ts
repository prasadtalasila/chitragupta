import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { vi } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";

import type { RenderedFiles } from "@/api/generated/api/rendered-files";
import { postWrite } from "@/api/outputs";
import RenderView from "@/outputs/RenderView.vue";
import { useRenderedStore } from "@/stores/rendered";
import { useStepsStore } from "@/stores/steps";

import { rendered } from "./rendered-data";
import { DRAFT, RENDERED } from "./steps-data";

const mounted: { unmount(): void }[] = [];

export function leave(): void {
  for (const wrapper of mounted.splice(0)) wrapper.unmount();
}

export function page() {
  const history = createMemoryHistory();
  history.replace("/drafts/dt-overview/survey");
  const router = createRouter({ history, routes: [{ path: "/:rest(.*)*", component: { render: () => null } }] });
  const wrapper = mount(RenderView, {
    props: { draft: DRAFT },
    attachTo: document.body,
    global: { plugins: [router] },
  });
  mounted.push(wrapper);
  return wrapper;
}

export async function settled(): Promise<void> {
  await vi.dynamicImportSettled();
  await flushPromises();
  await flushPromises();
}

// The page over its real stores; only the reads and the writes are answered here.
export async function renderPage(files: RenderedFiles | null = rendered()) {
  setActivePinia(createPinia());
  const store = useRenderedStore();
  if (files) store.drafts[DRAFT] = { state: "ready", files, problem: null };
  const refresh = vi.spyOn(store, "refresh").mockResolvedValue();
  const steps = vi.spyOn(useStepsStore(), "refresh").mockResolvedValue();
  const wrapper = page();
  await settled();
  return { wrapper, store, refresh, steps };
}

export function find(selector: string): HTMLElement {
  const found = document.querySelector<HTMLElement>(selector);
  if (!found) throw new Error(`Nothing matches ${selector}.`);
  return found;
}

export function words(selector: string): string {
  return find(selector).textContent!.replace(/\s+/g, " ").trim();
}

export async function press(selector: string): Promise<void> {
  find(selector).click();
  await settled();
}

export async function choose(choice: "defaults" | "customize"): Promise<void> {
  await press("[data-rerender]");
  await press(`[data-choice="${choice}"]`);
}

export async function type(field: string, value: string): Promise<void> {
  const input = find(`[data-field="${field}"] input`) as HTMLInputElement;
  input.value = value;
  input.dispatchEvent(new Event("input"));
  await settled();
}

export async function submit(): Promise<void> {
  find("[data-render-form] form").dispatchEvent(new Event("submit", { cancelable: true }));
  await settled();
}

export const bodies = () => vi.mocked(postWrite).mock.calls.map(([, body]) => body);

// Each write waits until it is let go, by its answer or its refusal.
export function heldWrites() {
  const waiting: ((answer: unknown) => void)[] = [];
  vi.mocked(postWrite).mockImplementation(
    () => new Promise((done, fail) => waiting.push((answer) => (answer instanceof Error ? fail(answer) : done((answer ?? RENDERED) as typeof RENDERED)))),
  );
  return async (answer?: unknown) => {
    waiting.shift()!(answer);
    await settled();
  };
}
