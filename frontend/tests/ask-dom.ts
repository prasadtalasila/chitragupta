import { vi } from "vitest";

import { Refusal } from "@/api/client";
import * as topicsApi from "@/api/topics";
import type { Ask } from "@/api/topics";

import { settled } from "./topics-dom";
import { answerFor, GRAPH } from "./topics-fixture";

export const PAGE = "/corpus/discover";
export const on = (query: string) => `${PAGE}?${query}`;
export const pair = (a: string, b: string) => `a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`;
export const one = <T extends HTMLElement>(selector: string) => document.querySelector(selector) as T;
export const answer = () => one("[data-answer]");
export const said = () => answer().textContent!.replace(/\s+/g, " ").trim();
export const field = (name: string) => one<HTMLInputElement>(`#ask-${name}`);
export const fields = () => [...document.querySelectorAll("[data-ask-fields] input")].map((input) => input.id.replace("ask-", ""));
export const links = (root: ParentNode = answer()) => [...root.querySelectorAll("a")].map((link) => link.getAttribute("href"));

export async function type(name: string, value: string, end: "input" | "change" | "enter" = "change") {
  const input = field(name);
  input.value = value;
  input.dispatchEvent(new Event("input"));
  if (end === "change") input.dispatchEvent(new Event("change"));
  if (end === "enter") input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  await settled();
}

export async function choose(question: string) {
  const select = one<HTMLSelectElement>("#ask-question");
  select.value = question;
  select.dispatchEvent(new Event("change"));
  await settled();
}

export const at = (router: { currentRoute: { value: { fullPath: string } } }) => decodeURIComponent(router.currentRoute.value.fullPath);

export function plain() {
  const asks: Ask[] = [];
  const loaded = vi.spyOn(topicsApi, "getTopicGraph").mockResolvedValue(GRAPH);
  const used = vi.spyOn(topicsApi, "getDraftUse").mockRejectedValue(new Refusal("409"));
  const asked = vi.spyOn(topicsApi, "discover").mockImplementation((ask) => {
    asks.push(ask);
    return Promise.resolve(answerFor(ask));
  });
  return { asks, loaded, asked, used };
}
