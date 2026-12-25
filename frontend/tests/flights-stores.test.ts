import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { useBookStore } from "@/stores/book";
import { tokensKey, useTokensStore } from "@/stores/tokens";

import { BOOK, pipeline } from "./book-data";
import { answer } from "./corpus-data";
import { tokensAnswer } from "./tokens-data";

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
});

function held(reply: (count: number) => unknown) {
  const answers: (() => void)[] = [];
  const fetcher = vi.fn(() => new Promise((done) => answers.push(() => void answer(reply(answers.length)).then(done))));
  vi.stubGlobal("fetch", fetcher);
  return { answers, fetcher };
}

describe("a refresh asked while a read is out", () => {
  it("gets the book's pipeline read again once that read lands, shared by every such ask", async () => {
    const { answers, fetcher } = held((count) => pipeline({ book: count > 1 ? "later" : BOOK }));
    const books = useBookStore();
    const first = books.refresh(BOOK);
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
    const later = [books.refresh(BOOK), books.refresh(BOOK)];
    answers[0]!();
    await first;
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    answers[1]!();
    await Promise.all(later);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(books.books[BOOK]?.pipeline?.book).toBe("later");
  });

  it("gets the token log read again once that read lands, shared by every such ask", async () => {
    const { answers, fetcher } = held((count) => tokensAnswer({ lines: count }));
    const tokens = useTokensStore();
    const first = tokens.refresh("draft");
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
    const later = [tokens.refresh("draft"), tokens.refresh("draft")];
    answers[0]!();
    await first;
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    answers[1]!();
    await Promise.all(later);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(tokens.answers[tokensKey("draft", "")]?.payload?.lines).toBe(2);
  });
});
