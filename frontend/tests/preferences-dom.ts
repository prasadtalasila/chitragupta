import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, expect, vi } from "vitest";

import * as client from "@/api/client";
import { forgetFixes } from "@/cards/style/held";
import { buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { type preferencesServer, UTILIZE } from "./preferences-data";
import { click } from "./sources-dom";
import { DRAFT } from "./style-cards-data";

export const LIST = "/api/draft/preferences/list";
export const ACCEPT = "/api/draft/preferences/accept";
export const REMOVE = "/api/draft/preferences/remove";
export const STYLE = "/api/draft/style";
export const REFUSED = () => answer({ refusal: { reason: "conflict", message: "Another command holds the preferences.", exit_code: 1 } }, 409);
export const LOADED = "[data-style-card]";
export const WORDY = '[data-style-card="w.0001"]';

export type Server = ReturnType<typeof preferencesServer>;
export const panel = () => document.querySelector<HTMLElement>("[data-preferences]");
export const question = () => document.querySelector<HTMLElement>('section[aria-label="Suggested preference"]');
export const done = () => document.querySelector<HTMLElement>("[data-preference-said]");
export const dialog = () => document.querySelector<HTMLElement>("[data-preference-list]");
export const rows = () => [...document.querySelectorAll<HTMLElement>("[data-preference]")];
export const named = (within: ParentNode, name: string) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent!.trim() === name)!;
export const pieces = (within: Node) => {
  const walker = document.createTreeWalker(within, NodeFilter.SHOW_TEXT);
  const found: string[] = [];
  while (walker.nextNode()) found.push(walker.currentNode.textContent!.replace(/\s+/g, " ").trim());
  return found.filter(Boolean).join(" ");
};
export const underlined = () => [...document.querySelectorAll(".cm-style-suggestion")].map((found) => found.textContent);
export const view = () => EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
export const type = async (words: string) => {
  view().dispatch({ changes: { from: view().state.doc.length, insert: words } });
  await settle();
};
export const save = () => click(document.querySelector<HTMLElement>("[data-editor-save]")!);
export const open = () => click(document.querySelector<HTMLElement>("[data-open-preferences]")!);

export async function opened(props: Record<string, unknown> = {}) {
  const mounted = await mountWithApp(DraftEditor, { draft: DRAFT, ...props });
  await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
  await settle();
  return mounted;
}

export function leftOut(server: Server): void {
  server.state.silenced = 1;
  server.state.findings = server.state.findings.filter((one) => one.rule !== UTILIZE.rule);
}

export function reported(server: Server, all: Server["state"]["findings"]): void {
  server.state.silenced = 0;
  server.state.findings = all;
}

export function asPerson(): void {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    vi.stubGlobal("innerWidth", 1440);
    client.adoptToken(window);
  });

  afterEach(() => {
    unmountAll();
    buffers.clear();
    forgetFixes(DRAFT);
    localStorage.clear();
  });
}
