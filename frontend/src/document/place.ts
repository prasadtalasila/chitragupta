function lone(lines: readonly string[]): Map<string, number> {
  const found = new Map<string, number>();
  lines.forEach((line, index) => found.set(line, found.has(line) ? -1 : index));
  return found;
}

// The line of `after` where the reader's `line` of `before` is now, found from the nearest line both texts have once.
export function sameLine(before: string, after: string, line: number): number {
  const lines = before.split("\n");
  const [was, now] = [lone(lines), lone(after.split("\n"))];
  for (let away = 0; away < lines.length; away++) {
    for (const at of [line - 1 + away, line - 1 - away]) {
      const text = lines[at]?.trim() ? lines[at]! : null;
      if (text === null || was.get(text) === -1) continue;
      const found = now.get(text) ?? -1;
      if (found !== -1) return Math.max(1, line + found - at);
    }
  }
  return line;
}
