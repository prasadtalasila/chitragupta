// cytoscape parses neither light-dark() nor oklch(): a token is resolved on a probe through the CSSOM, which
// style-src 'self' allows, and read back as sRGB from one canvas pixel where the browser has a canvas.
export function readTokens<T extends string>(host: HTMLElement, tokens: readonly T[]): Record<T, string> {
  const probe = host.ownerDocument.createElement("span");
  host.append(probe);
  const pixel = host.ownerDocument.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const read = (token: T): string => {
    probe.style.color = `var(--${token})`;
    const css = getComputedStyle(probe).color;
    if (!pixel) return css;
    pixel.clearRect(0, 0, 1, 1);
    pixel.fillStyle = css;
    pixel.fillRect(0, 0, 1, 1);
    const [r, g, b] = pixel.getImageData(0, 0, 1, 1).data;
    return `rgb(${r}, ${g}, ${b})`;
  };
  const found = Object.fromEntries(tokens.map((token) => [token, read(token)])) as Record<T, string>;
  probe.remove();
  return found;
}
