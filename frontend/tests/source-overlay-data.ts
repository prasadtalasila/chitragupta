import { createHash } from "node:crypto";
import { flushPromises } from "@vue/test-utils";
import { expect, vi } from "vitest";
import { h, nextTick, ref } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import type { SourceCard, SourcePassage, SourceSupport } from "@/api/generated/review/sources";
import SourceOverlay from "@/paper/SourceOverlay.vue";
import { usePaperStore } from "@/stores/paper";

import { mountWithApp } from "./helpers";
import { FACTORY } from "./paper-dom";

export const TEXTS = [
  "Methods. We surveyed deployments in four plants.",
  "Results. A deployment counted as a twin only when data flowed in both directions without manual transfer.",
  "Of the 43 deployments reviewed, 28 met only the criteria of a digital shadow: data flowed from the physical object to the model, never back.",
  "The remaining 15 closed the loop through operator approval of each command.",
  "Discussion. Operator approval slows the loop.",
  "Twins that act on their own were rare.",
];

export const digest = (text: string) => createHash("sha256").update(text, "utf8").digest("hex");

export const PAPER: PaperPayload = {
  citekey: FACTORY,
  title: "A Digital Twin on the Factory Floor",
  status: "parsed",
  source: "docling",
  reason: null,
  passages: TEXTS.map((text, index) => ({ page: index < 4 ? 4 : 6, label: "text", text, quotable: true })),
};

export function passageAt(index: number, hint: number | null = index): SourcePassage {
  return { page: PAPER.passages[index]!.page, text: TEXTS[index]!, digest: digest(TEXTS[index]!), index: hint, count: TEXTS.length };
}

export const same = (score: number): SourceSupport => ({ score, same_passage: true, passage: null, passage_known: true, stale: false });

export function card(fields: Partial<SourceCard> = {}): SourceCard {
  return {
    id: "id-factory",
    key: "id-factory:14:0",
    line: 14,
    citekey: FACTORY,
    claim: "Most surveyed systems were described as twins but are very often considered shadows.",
    band: "supported",
    state: "supported",
    passage: passageAt(2),
    support: same(0.97),
    note: null,
    span: { from_line: 14, from_col: 0, to_line: 14, to_col: 80 },
    agenda_ids: [],
    accepted_ids: [],
    ...fields,
  };
}

export function paperServer(paper: PaperPayload = PAPER) {
  return vi.fn((path: string) => {
    const known = new URL(path, "http://x").searchParams.get("citekey") === paper.citekey;
    const body = known ? paper : { refusal: { reason: "not_found", message: "not in the corpus", exit_code: 1 } };
    return Promise.resolve({ ok: known, status: known ? 200 : 404, json: () => Promise.resolve(body) });
  });
}

export async function settled(): Promise<void> {
  for (let round = 0; round < 4; round++) {
    await flushPromises();
    await nextTick();
  }
}

export async function overlay(shown: SourceCard = card(), other = false, before: (store: ReturnType<typeof usePaperStore>) => void = () => undefined) {
  const opener = document.createElement("button");
  opener.textContent = "See source";
  document.body.append(opener);
  const open = ref(false);
  const closed = vi.fn(() => (open.value = false));
  const mounted = await mountWithApp({ setup: () => () => (open.value ? h(SourceOverlay, { card: shown, other, onClose: closed }) : null) });
  before(usePaperStore(mounted.pinia));
  opener.focus();
  open.value = true;
  await settled();
  await vi.dynamicImportSettled();
  await settled();
  await vi.waitFor(() => expect(document.body.textContent).not.toContain("Finding the passage…"));
  return { ...mounted, opener, closed };
}

export const dialog = () => document.querySelector<HTMLElement>("[data-source-overlay]")!;
export const said = (found: Element | null = dialog()) => found!.textContent!.replace(/\s+/g, " ").trim();
export const passages = () => [...dialog().querySelectorAll<HTMLElement>("article[data-passage]")].map((found) => found.dataset.index);
export const named = (name: string) => [...dialog().querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent!.trim() === name);
