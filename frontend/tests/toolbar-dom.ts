import { vi } from "vitest";

const TOOL = 100;
const VIEW = 200;
const GAP = 4;

// jsdom lays nothing out: every tool is 100px wide, and the bar has room for `tools` of them beside the menu; null is no layout.
export function sizeTools(tools: number | null): (next: number | null) => void {
  let now = tools;
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockImplementation(function (this: HTMLElement) {
    return this.hasAttribute("data-tool-id") ? TOOL : this.getAttribute("role") === "group" ? VIEW : 0;
  });
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(function (this: HTMLElement) {
    return this.getAttribute("role") !== "toolbar" || now === null ? 0 : VIEW + 8 + GAP + now * (TOOL + GAP) + 44;
  });
  return (next) => (now = next);
}
