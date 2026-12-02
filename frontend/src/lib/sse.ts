export interface SseMessage {
  id: string | null;
  event: string;
  data: string;
}

// The text/event-stream format, read field by field; nothing in it is ever evaluated.
export class SseParser {
  private buffer = "";
  private id: string | null = null;
  private event = "";
  private data: string[] = [];

  push(chunk: string): SseMessage[] {
    this.buffer += chunk;
    const found: SseMessage[] = [];
    let ending = /\r\n|\r|\n/.exec(this.buffer);
    // A CR at the end may be half of a CRLF the next chunk completes.
    while (ending && !(ending[0] === "\r" && ending.index === this.buffer.length - 1)) {
      this.line(this.buffer.slice(0, ending.index), found);
      this.buffer = this.buffer.slice(ending.index + ending[0].length);
      ending = /\r\n|\r|\n/.exec(this.buffer);
    }
    return found;
  }

  end(): SseMessage[] {
    const found: SseMessage[] = [];
    const rest = this.buffer.replace(/\r$/, "");
    this.buffer = "";
    if (rest) this.line(rest, found);
    this.line("", found);
    return found;
  }

  private line(line: string, found: SseMessage[]): void {
    if (line === "") return this.dispatch(found);
    if (line.startsWith(":")) return;
    const colon = line.indexOf(":");
    const field = colon < 0 ? line : line.slice(0, colon);
    const value = colon < 0 ? "" : line.slice(colon + 1).replace(/^ /, "");
    if (field === "data") this.data.push(value);
    else if (field === "event") this.event = value;
    else if (field === "id" && !value.includes("\u0000")) this.id = value;
  }

  private dispatch(found: SseMessage[]): void {
    if (this.data.length) found.push({ id: this.id, event: this.event || "message", data: this.data.join("\n") });
    this.id = null;
    this.event = "";
    this.data = [];
  }
}
