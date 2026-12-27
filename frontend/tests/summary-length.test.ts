import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { answer } from "./corpus-data";
import { unmountAll } from "./helpers";
import { posted, QUERY } from "./query-data";
import { button, page, queryAt, rested, stubQueryPage } from "./query-dom";

const ASK = "/api/agent/summary";
const KEPT = "chitragupta.query.words";
const AT = `/corpus/query?q=${QUERY}`;
const SUMMARY = { [ASK]: () => answer({ id: "0123456789abcdef" }, 202) };

beforeEach(stubQueryPage);
afterEach(unmountAll);

const slider = () => page().querySelector<HTMLInputElement>("#query-words");
const shown = () => page().querySelector("[data-query-length] output")?.textContent;

async function slide(to: number) {
  slider()!.value = String(to);
  slider()!.dispatchEvent(new Event("input"));
  await rested();
}

describe("how long the summary is", () => {
  it("starts at the server's default, in the server's range, and says its value in words", async () => {
    const { fetcher } = await queryAt(AT, SUMMARY);
    expect(["min", "max", "step"].map((name) => slider()!.getAttribute(name))).toEqual(["100", "600", "50"]);
    expect(slider()!.value).toBe("200");
    expect(slider()!.getAttribute("aria-valuetext")).toBe("200 words");
    expect(page().querySelector('label[for="query-words"]')!.textContent).toBe("Summary length");
    button("Summarise with agent").click();
    await rested();
    expect(posted(fetcher, ASK)[0]).toMatchObject({ words: 200 });
  });

  it("asks for the length chosen, and remembers it", async () => {
    const { fetcher } = await queryAt(AT, SUMMARY);
    await slide(450);
    expect(shown()).toBe("450 words");
    expect(slider()!.getAttribute("aria-valuetext")).toBe("450 words");
    button("Summarise with agent").click();
    await rested();
    expect(posted(fetcher, ASK)[0]).toMatchObject({ words: 450 });
    expect(localStorage.getItem(KEPT)).toBe("450");
    unmountAll();
    await queryAt(AT, SUMMARY);
    expect(slider()!.value).toBe("450");
  });

  it.each(["50", "601", "210", "many", ""])("takes the default for a kept length of %j", async (kept) => {
    localStorage.setItem(KEPT, kept);
    await queryAt(AT, SUMMARY);
    expect(slider()!.value).toBe("200");
  });

  it("leaves the length to the server while its range is unknown", async () => {
    const { fetcher } = await queryAt(AT, { ...SUMMARY, state: () => answer({}, 500) });
    expect(slider()).toBeNull();
    button("Summarise with agent").click();
    await rested();
    expect(posted(fetcher, ASK)[0]).not.toHaveProperty("words");
  });
});
