import { describe, expect, it } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { createEditor } from "@/editor/codemirror";
import DraftEditor from "@/editor/DraftEditor.vue";
import { liveFindings, SPELLING, type StyleFinding } from "@/editor/findings";

import { answer } from "./corpus-data";
import { settle } from "./landing-dom";
import { card, content, HEX, idle, live, LIVE, opened, SAVED, server, TEXT, type, typing, underlined } from "./spelling-dom";
import { DRAFT, style } from "./style-cards-data";
// What `draft style --json` answered for the sample survey with no Vale on PATH.
import noVale from "./style-no-vale.json";

describe("live spelling findings", () => {
  it("places a finding with columns, a whole line, or none", () => {
    const text = "😀 teh\nsecond\n";
    const findings = [live("a", "teh", 1, 3), { id: "b", check: "spelling", rule: SPELLING, severity: "error", message: "m", match: "x", line: 2 }, { id: "c", check: "spelling", rule: SPELLING, severity: "odd", message: "m", match: "y" }];
    expect(liveFindings({ draft: DRAFT, findings, warnings: [] }, text)).toMatchObject([
      { id: "a", line: 1, from: 3, to: 6, level: "warning", live: true },
      { id: "b", line: 2, level: "error", severity: "error" },
      { id: "c", line: 0, level: "suggestion" },
    ]);
  });

  it("replaces one rule's underlines and leaves the others where they moved to", () => {
    const editor = createEditor(document.body.appendChild(document.createElement("div")), "aa bb cc", "markdown", undefined, () => undefined);
    const one = (id: string, rule: string, from: number, extra: object = {}) => ({ id, rule, match: "", line: 1, level: "warning", from, to: from + 2, ...extra }) as StyleFinding;
    editor.mark([one("s", SPELLING, 0), one("d", SPELLING, 3, { dismissed: {} }), one("o", "Other.Rule", 6)]);
    editor.replace("xx aa bb cc");
    editor.mark([one("s", SPELLING, 0), one("d", SPELLING, 3, { dismissed: {} }), one("o", "Other.Rule", 6)]);
    editor.replaceRule(SPELLING, [one("n", SPELLING, 9)]);
    expect(underlined()).toEqual(["bb", "cc"]);
    expect(editor.place("d").from).toBe(3);
    expect(() => editor.place("s")).toThrow();
    editor.destroy();
    document.body.innerHTML = "";
  });
});

describe("typing runs", () => {
  typing();

  it("runs once, after 1,000 ms without a change, on the text as it is", async () => {
    const { calls } = server();
    await opened();
    expect(calls()).toHaveLength(0);
    await type("a");
    await idle(600);
    await type("b");
    await idle(600);
    expect(calls()).toHaveLength(0);
    await idle(600);
    expect(calls()).toHaveLength(1);
    expect(JSON.parse(String(calls()[0]![1]!.body))).toEqual({ draft: DRAFT, text: `ba${TEXT}` });
  });

  it("never has two runs in flight, and drops an answer for text that has changed", async () => {
    const answers: ((value: unknown) => void)[] = [];
    const { calls } = server({ live: () => new Promise((resolve) => answers.push(resolve)) });
    await opened();
    await type("a");
    await idle();
    await type("b");
    await idle();
    expect(calls()).toHaveLength(1);
    answers[0]!(await answer({ ...LIVE, findings: [live("x.1", "data", 2, 16)] }));
    await settle();
    expect(underlined()).not.toContain("data");
    expect(calls()).toHaveLength(2);
    answers[1]!(await answer(LIVE));
    await settle();
    expect(underlined()).toContain("recieve");
  });

  it("keeps the other rules' saved underlines and cards, and a dismissed spelling row", async () => {
    server({ live: () => answer({ ...LIVE, findings: [live("r.2", "recieve", 2, 4)] }) });
    await opened();
    expect(underlined()).toEqual(["recieve", "very"]);
    await type("\n");
    await idle();
    expect(underlined()).toContain("very");
    expect(card("w.1").querySelector("[data-settled]")).toBeNull();
    expect(card("r.1")).toBeNull();
    expect(card("r.2")).not.toBeNull();
  });

  it("shows a live finding of an edited sentence as live, not as edited", async () => {
    server();
    await opened();
    await type("again ", TEXT.indexOf(" data"));
    expect(card("r.1").querySelector("[data-settled]")).not.toBeNull();
    await idle();
    expect(card("r.1").querySelector("[data-settled]")).toBeNull();
  });

  it("turns the browser's checker off once a spelling result is in, with the draft's language", async () => {
    server();
    await opened();
    expect(content().getAttribute("spellcheck")).toBe("false");
    expect(content().getAttribute("lang")).toBe("en-GB");
  });

  it("leaves the browser's checker on when spelling was not checked, and says why once", async () => {
    const report = style(SAVED);
    Object.assign(report.drafts[0]!, { spelling_error: "vale is not on PATH", language: null });
    server({ styled: () => answer(report), live: () => answer({ ...LIVE, findings: [], warnings: ["vale is not on PATH"] }) });
    await opened();
    expect(content().getAttribute("spellcheck")).toBe("true");
    expect(content().hasAttribute("lang")).toBe(false);
    await type("a");
    await idle();
    expect(document.body.textContent!.split("vale is not on PATH")).toHaveLength(2);
    expect(underlined()).toContain("recieve");
  });

  it("says why where a check with no Vale ran no spelling, and leaves the browser's checker on", async () => {
    server({ styled: () => answer(noVale) });
    await opened();
    expect(content().getAttribute("spellcheck")).toBe("true");
    expect(document.body.textContent).toContain("vale is not on PATH, so no prose or spelling check ran.");
  });

  it("turns the browser's checker back on after a failed run", async () => {
    let fail = false;
    server({ live: () => (fail ? answer({ detail: "boom" }, 500) : answer(LIVE)) });
    await opened();
    await type("a");
    await idle();
    expect(content().getAttribute("spellcheck")).toBe("false");
    fail = true;
    await type("b");
    await idle();
    expect(content().getAttribute("spellcheck")).toBe("true");
    expect(document.body.textContent).toContain("spelling was not checked:");
  });

  it("ignores a run that answers or fails after the text was replaced", async () => {
    const answers: ((value: unknown) => void)[] = [];
    server({ live: () => new Promise((resolve) => answers.push(resolve)) });
    const { wrapper } = await opened();
    await type("a");
    await idle();
    await (wrapper.findComponent(DraftEditor).vm as unknown as { drop(): Promise<void> }).drop();
    answers[0]!(await answer({ detail: "boom" }, 500));
    await idle();
    expect(document.body.textContent).not.toContain("spelling was not checked:");
  });

  it("runs on a kept unsaved text when the editor opens again", async () => {
    const { calls } = server();
    buffers.set(bufferKey(DRAFT, null), { text: "x", expect: HEX, base: null });
    await opened();
    await idle();
    expect(calls()).toHaveLength(1);
  });

  it("runs nothing for a dossier's own file", async () => {
    const { calls, fetcher } = server();
    fetcher.mockImplementation(() => answer({ draft: DRAFT, name: "scope.md", text: "x", expect: HEX, editable: true }));
    await opened({ name: "scope.md" });
    await type("a");
    await idle();
    expect(calls()).toHaveLength(0);
    expect(content().getAttribute("spellcheck")).toBe("true");
  });
});
