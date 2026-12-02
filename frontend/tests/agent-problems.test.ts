import { beforeEach, describe, expect, it } from "vitest";

import { noticeOf, problemOf, retryDelay } from "@/agent/problems";
import { TAB_KEY, tabOf } from "@/agent/tab";
import { Refusal } from "@/api/client";

beforeEach(() => sessionStorage.clear());

describe("the tab key", () => {
  it("makes a tab key once per browser tab, in sessionStorage", () => {
    const tab = tabOf(window);
    expect(tab).toMatch(/^[A-Za-z0-9-]{36}$/);
    expect(sessionStorage.getItem(TAB_KEY)).toBe(tab);
    expect(tabOf(window)).toBe(tab);
  });

  it("replaces a stored key the server would refuse", () => {
    sessionStorage.setItem(TAB_KEY, "no spaces allowed");
    expect(tabOf(window)).not.toBe("no spaces allowed");
  });
});

describe("problemOf and retryDelay", () => {
  it.each([
    [new TypeError("network"), null],
    [new Refusal("no answer"), null],
    [new Refusal("503", "the server is stopping"), null],
    [new Refusal("no token"), "This page has no token. Open the URL printed in the terminal where you ran chitragupta webapp."],
    [new Refusal("401"), "The server refused this page (401). Open the URL"],
    [new Refusal("403"), "The server refused this page (403)."],
    [new Refusal("shape", "/state"), "The server sent an event this page cannot read (/state)."],
    [new Refusal("422", "bad tab"), "The agent could not start (422: bad tab)."],
    [new Refusal("400"), "The agent could not start (400)."],
  ])("says %s means %s", (error, text) => {
    const found = problemOf(error);
    if (text === null) expect(found).toBeNull();
    else expect(found).toContain(text);
  });

  it("words a refused call by the server's detail, else its code, and anything else as no answer", () => {
    expect(noticeOf(new Refusal("409", "busy"))).toBe("busy");
    expect(noticeOf(new Refusal("500"))).toBe("The webapp could not send that (500).");
    expect(noticeOf(new TypeError("x"))).toBe("The webapp could not send that (no answer).");
  });

  it("waits 1, 2, 4 and 8 seconds, then every 10", () => {
    expect([0, 1, 2, 3, 4, 9].map(retryDelay)).toEqual([1000, 2000, 4000, 8000, 10000, 10000]);
  });
});
