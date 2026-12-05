import { afterEach, describe, expect, it, vi } from "vitest";

import { paletteOf, styleOf, TOKENS } from "@/topics/palette";

afterEach(() => vi.restoreAllMocks());

describe("the canvas's colours", () => {
  it("come from the tokens through the CSSOM, the probe removed after", () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    vi.spyOn(window, "getComputedStyle").mockImplementation((element) => ({ color: (element as HTMLElement).style.color }) as CSSStyleDeclaration);
    const host = document.createElement("div");
    const found = paletteOf(host);
    expect(Object.keys(found)).toEqual([...TOKENS]);
    expect(found["topic-seed"]).toBe("var(--topic-seed)");
    expect(host.children).toHaveLength(0);
  });

  it("are read back as sRGB from one canvas pixel where there is a canvas", () => {
    const pixel = { clearRect: vi.fn(), fillRect: vi.fn(), fillStyle: "", getImageData: () => ({ data: [10, 20, 30, 255] }) };
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(pixel as never);
    expect(paletteOf(document.createElement("div")).foreground).toBe("rgb(10, 20, 30)");
  });

  it("are the only colours in the style sheet", () => {
    const colour = Object.fromEntries(TOKENS.map((token) => [token, `#${token}`])) as never;
    const text = JSON.stringify(styleOf(colour));
    const used = [...text.matchAll(/"(#[a-z-]+)"/g)].map((match) => match[1]);
    expect(new Set(used)).toEqual(new Set(TOKENS.map((token) => `#${token}`)));
    expect(text).not.toMatch(/rgb|hsl|oklch/);
  });
});
