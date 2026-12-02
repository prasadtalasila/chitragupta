import { describe, expect, it } from "vitest";

import { SseParser } from "@/lib/sse";

function parse(chunks: string[]) {
  const parser = new SseParser();
  return [...chunks.flatMap((chunk) => parser.push(chunk)), ...parser.end()];
}

describe("SseParser", () => {
  it("reads one message with an id, an event and data", () => {
    expect(parse(["id: 3\nevent: text\ndata: {\"a\":1}\n\n"])).toEqual([
      { id: "3", event: "text", data: '{"a":1}' },
    ]);
  });

  it("reads a message split across chunks at any point", () => {
    const whole = "id: 1\nevent: session\ndata: hello\n\nid: 2\ndata: world\n\n";
    for (let at = 1; at < whole.length; at += 1) {
      expect(parse([whole.slice(0, at), whole.slice(at)])).toEqual([
        { id: "1", event: "session", data: "hello" },
        { id: "2", event: "message", data: "world" },
      ]);
    }
  });

  it("joins multi-line data with newlines", () => {
    expect(parse(["data: one\ndata: two\ndata\n\n"])).toEqual([{ id: null, event: "message", data: "one\ntwo\n" }]);
  });

  it("skips comments, such as the keepalive", () => {
    expect(parse([": keepalive\n\n", "data: x\n: inside\n\n"])).toEqual([{ id: null, event: "message", data: "x" }]);
  });

  it("reads CRLF and lone CR line ends, a CRLF split between chunks included", () => {
    expect(parse(["data: a\r", "\ndata: b\r\r\n", "data: c\r\r"])).toEqual([
      { id: null, event: "message", data: "a\nb" },
      { id: null, event: "message", data: "c" },
    ]);
  });

  it("dispatches a final block with no blank line after it", () => {
    expect(parse(["event: closed\ndata: last"])).toEqual([{ id: null, event: "closed", data: "last" }]);
  });

  it("keeps the value's own spaces after the first, and ignores unknown fields and dataless blocks", () => {
    expect(parse(["retry: 10\nevent: lone\n\ndata:  two spaces\nfoo: bar\n\n"])).toEqual([
      { id: null, event: "message", data: " two spaces" },
    ]);
  });

  it("ignores an id holding a NUL", () => {
    expect(parse(["id: a\u0000b\ndata: x\n\n"])).toEqual([{ id: null, event: "message", data: "x" }]);
  });

  it("returns nothing at the end when nothing is left", () => {
    const parser = new SseParser();
    expect(parser.push("data: x\n\n")).toHaveLength(1);
    expect(parser.end()).toEqual([]);
  });
});
