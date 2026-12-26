import { mount } from "@vue/test-utils";
import { vi } from "vitest";
import { defineComponent, h, type PropType, ref, type Ref } from "vue";

import CardPanel from "@/cards/CardPanel.vue";
import type { CardRow, CardType, View } from "@/cards/types";

import { settle } from "./landing-dom";

const Summary = defineComponent({
  props: { row: { type: Object as PropType<CardRow>, required: true } },
  setup: (props) => () => h("span", `${props.row.id} on ${props.row.line}`),
});
const Quick = defineComponent({
  props: { row: { type: Object as PropType<CardRow>, required: true } },
  emits: ["open"],
  setup: (props, { emit }) => () => h("button", { type: "button", "data-quick": props.row.id, onClick: () => emit("open") }, "Go"),
});
const Detail = defineComponent({
  props: { row: { type: Object as PropType<CardRow>, required: true } },
  setup: (props) => () => h("p", { "data-detail": props.row.id }, `all about ${props.row.id}`),
});
export const Report = defineComponent({ setup: () => () => h("p", { "data-type-report": "" }, ["Report: 2 days old ", h("button", { type: "button", "data-run": "", "data-fake-run": "" }, "Run…")]) });
export const Messages = defineComponent({
  setup() {
    const undone = ref(false);
    return () => (undone.value ? null : h("p", { "data-fake-toast": "" }, ["Accepted n1 · ", h("button", { type: "button", onClick: () => (undone.value = true) }, "Undo")]));
  },
});

export function kind(name: string, rows: Ref<CardRow[]>, views: View[] = ["edit", "read"], extra: Partial<CardType> = {}): CardType {
  return {
    name,
    tone: name === "Notes" ? "blue" : "orange",
    views,
    filters: [
      { key: "all", label: "All", test: () => true },
      { key: "bad", label: "Bad", test: (row) => row.worst > 1 },
      { key: "mild", label: "Mild", test: (row) => row.worst === 1 },
    ],
    rows: () => rows.value,
    attrs: (row) => ({ "data-fake": row.id }),
    summary: Summary,
    quick: Quick,
    detail: Detail,
    ...extra,
  };
}

export const row = (id: string, line: number, worst = 1): CardRow => ({ id, line, worst });
export const notes = () => ref([row("n1", 1), row("n2", 2, 3), row("n3", 10)]);
export const marks = () => ref([row("m1", 20, 2)]);
const wrappers: { unmount(): void }[] = [];
export const scroller = document.createElement("div");

export function panel(types: CardType[], view: View = "edit", draft = "content/drafts/a.md") {
  const dots = vi.fn();
  const wrapper = mount(CardPanel, {
    props: { draft, view, types, anchor: (found: CardRow) => ({ top: found.line * 20, at: found.line }), revision: 0, scroller, onDots: dots },
    slots: { default: () => h("div", { "data-text": "" }) },
    attachTo: document.body,
  });
  wrappers.push(wrapper);
  return { wrapper, dots };
}

export const all = (selector: string) => [...document.querySelectorAll<HTMLElement>(selector)];
export const one = (selector: string) => document.querySelector<HTMLElement>(selector)!;
export const texts = (selector: string) => all(selector).map((found) => found.textContent!.trim().replace(/\s+/g, " "));
export const rowIds = () => all("[data-card-row]").map((found) => found.getAttribute("data-fake"));
export const expanded = (id: string) => one(`[data-fake="${id}"] [data-row-toggle]`).getAttribute("aria-expanded");

export const MENU = "[data-cards-menu]";
export const HEAD = "[data-cards-head]";

export async function menu(): Promise<void> {
  if (!document.querySelector(MENU)) await click("[data-cards-filters-toggle]");
}

export async function click(selector: string): Promise<void> {
  one(selector).click();
  await settle();
}

export function press(init: KeyboardEventInit): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { cancelable: true, ...init });
  window.dispatchEvent(event);
  return event;
}

export const chord = () => press({ code: "Digit7", key: "&", ctrlKey: true, shiftKey: true });

export function unmountEach(): void {
  for (const wrapper of wrappers.splice(0)) wrapper.unmount();
}

