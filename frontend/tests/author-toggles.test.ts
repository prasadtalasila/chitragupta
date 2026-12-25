import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { applyTint, namesPeople, tintOf } from "@/document/tint";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { stepsAt } from "./steps-dom";

const COUNTS = { words: 1, equations: 0, code: 0, figures: 0, written: 1, kept: 1, share: 25, declared: 0 };

function report(...authors: string[]) {
  return {
    verb: "review authorship",
    command: "c",
    version: "9",
    notice: "n",
    aid: "authorship",
    draft: DRAFT,
    rows: authors.map((author) => ({ author, ...COUNTS })),
    units: authors.length,
    tint: authors.map((author) => ({
      line: 1,
      start: 0,
      end: 1,
      kind: "word",
      skill: author === "agents" ? "survey-writer" : "",
      text: `${author}word`,
      author,
      declared: false,
    })),
    counted: "c",
    written: {},
    notes: [],
  };
}

function text(...authors: string[]) {
  return { draft: DRAFT, text: `${authors.map((author) => `${author}word`).join(" ")}\n`, expect: "e".repeat(64) };
}

const button = () => document.querySelector<HTMLButtonElement>("[data-tint]")!;
const toggles = () => [...document.querySelectorAll<HTMLButtonElement>("[data-author]")];
const marks = () => [...document.querySelectorAll<HTMLElement>("mark.agent-tint")];

async function press(target: HTMLElement): Promise<void> {
  target.click();
  await vi.dynamicImportSettled();
  await settle();
}

describe("applyTint with several authors", () => {
  it("walks past a hidden author's words without marking them", () => {
    const root = document.createElement("div");
    root.innerHTML = '<p data-line="1">the twin and the twin</p>';
    const range = { line: 1, kind: "word" as const, title: "t" };
    const ranges = [
      { ...range, text: "the twin", author: "ana", hue: 1 },
      { ...range, text: "and the twin", author: "agents", hue: 0 },
    ];
    applyTint(root, ranges, ["agents"]);
    expect(root.innerHTML).toBe(
      '<p data-line="1">the twin <mark class="agent-tint" title="t">and</mark> <mark class="agent-tint" title="t">the</mark> <mark class="agent-tint" title="t">twin</mark></p>',
    );
    applyTint(root, ranges, ["ana"]);
    expect([...root.querySelectorAll("mark")].map((mark) => [mark.textContent, mark.dataset.hue])).toEqual([
      ["the", "1"],
      ["twin", "1"],
    ]);
  });

  it("stays where it is for a hidden word the page does not show", () => {
    const root = document.createElement("div");
    root.innerHTML = '<p data-line="1">see <a href="https://twin.example">the page</a> agent words about the twin here</p>';
    const range = { line: 1, kind: "word" as const, title: "t" };
    const ranges = [
      { ...range, text: "see [the page](https://twin.example)", author: "ana", hue: 1 },
      { ...range, text: "agent words about the twin", author: "agents", hue: 0 },
    ];
    applyTint(root, ranges, ["agents"]);
    expect([...root.querySelectorAll("mark")].map((mark) => mark.textContent)).toEqual(["agent", "words", "about", "the", "twin"]);
  });

  it("walks past a hidden word a little further on, across elements", () => {
    const root = document.createElement("div");
    root.innerHTML = '<p data-line="1">1 extra <em>the</em> twin the twin</p>';
    const range = { line: 1, kind: "word" as const, title: "t", text: "the twin" };
    applyTint(root, [{ ...range, author: "ana", hue: 1 }, { ...range, author: "agents", hue: 0 }], ["agents"]);
    expect(root.querySelector("p")!.innerHTML).toBe('1 extra <em>the</em> twin <mark class="agent-tint" title="t">the</mark> <mark class="agent-tint" title="t">twin</mark>');
  });

  it("colours a whole unit by its author, passes hidden maths, and clears both", () => {
    const root = document.createElement("div");
    const maths = '<span class="katex"><annotation>x</annotation></span>';
    root.innerHTML = `<p data-line="1">${maths} ${maths}</p><pre data-line="3"><code>E</code></pre>`;
    const before = root.innerHTML;
    const ranges = [
      { line: 1, kind: "word" as const, text: "$x$", title: "t", author: "agents", hue: 0 },
      { line: 1, kind: "word" as const, text: "$x$", title: "t", author: "ana", hue: 1 },
      { line: 3, kind: "code" as const, text: "", title: "Created by ana", author: "ana", hue: 1 },
    ];
    applyTint(root, ranges, ["ana"]);
    const whole = [...root.querySelectorAll<HTMLElement>(".agent-tint-block")];
    expect(whole.map((found) => [found.tagName, found.dataset.hue])).toEqual([
      ["SPAN", "1"],
      ["PRE", "1"],
    ]);
    expect(root.querySelectorAll(".katex")[1]!.classList.contains("agent-tint-block")).toBe(true);
    applyTint(root, ranges, []);
    expect(root.innerHTML).toBe(before);
  });
});

describe("the contributors toggles", () => {
  let observer: ReturnType<typeof stubResizeObserver>;

  beforeEach(() => {
    observer = stubLanding();
  });

  afterEach(() => {
    Object.assign(tintOf(DRAFT), { on: false, problem: "", ranges: [], authors: [], shown: [] });
    unmountAll();
  });

  async function open(...authors: string[]): Promise<void> {
    await stepsAt(observer, 1440, { authorship: report(...authors), text: text(...authors) }, "?step=content&mode=read");
    await press(button());
  }

  it("stay away while nobody is named", async () => {
    await open("person", "agents");
    expect(button().textContent).toBe("Contributors");
    expect(toggles()).toEqual([]);
    expect(marks().map((mark) => [mark.textContent, mark.dataset.hue])).toEqual([["agentsword", undefined]]);
    expect(namesPeople(tintOf(DRAFT))).toBe(false);
    expect(tintOf(DRAFT).ranges.map((range) => range.author)).toEqual(["agents"]);
  });

  it("take the button's place once the report names a person, agents alone pressed", async () => {
    await open("ana", "ben", "person", "agents");
    expect(button().textContent).toBe("Contributors");
    expect(document.querySelector("[data-authors]")?.getAttribute("aria-label")).toBe("Highlight text by author");
    expect(toggles().map((found) => [found.textContent!.trim(), found.getAttribute("aria-pressed")])).toEqual([
      ["ana", "false"],
      ["ben", "false"],
      ["person", "false"],
      ["agents", "true"],
    ]);
    expect(marks().map((mark) => mark.textContent)).toEqual(["agentsword"]);
  });

  it("mark and clear their own author, named on hover", async () => {
    await open("ana", "ben", "person", "agents");
    for (const found of toggles().slice(0, 3)) await press(found);
    expect(marks().map((mark) => [mark.dataset.hue, mark.title])).toEqual([
      ["1", "Written by ana"],
      ["2", "Written by ben"],
      ["3", "Written by someone with no name set"],
      [undefined, "Untouched since survey-writer wrote it"],
    ]);
    await press(toggles()[0]!);
    expect(marks().map((mark) => mark.textContent)).toEqual(["benword", "personword", "agentsword"]);
  });

  it("say who created a whole unit", async () => {
    const held = report("ana", "person", "agents");
    held.tint = held.tint.map((range) => ({ ...range, kind: "code", text: "" }));
    await stepsAt(observer, 1440, { authorship: held, text: text("ana") }, "?step=content&mode=read");
    await press(button());
    expect(tintOf(DRAFT).ranges.map((range) => range.title)).toEqual(["Created by ana", "Created by someone with no name set", "Created by survey-writer"]);
  });

  it("go with the button, which starts again from agents", async () => {
    await open("ana", "agents");
    await press(toggles()[0]!);
    await press(button());
    expect(toggles()).toEqual([]);
    expect(marks()).toEqual([]);
    expect(button().textContent).toBe("Contributors");
    await press(button());
    expect(marks().map((mark) => mark.textContent)).toEqual(["agentsword"]);
  });

  it("repeat the colours past the sixth person", async () => {
    const people = ["a", "b", "c", "d", "e", "f", "g"];
    await open(...people, "agents");
    expect(toggles().map((found) => found.querySelector<HTMLElement>("[data-swatch]")!.dataset.hue)).toEqual(["1", "2", "3", "4", "5", "6", "1", undefined]);
  });
});
