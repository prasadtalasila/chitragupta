const MOVES: Readonly<Record<string, (index: number, last: number) => number>> = {
  ArrowUp: (index) => Math.max(0, index - 1),
  ArrowDown: (index, last) => Math.min(last, index + 1),
  Home: () => 0,
  End: (_index, last) => last,
};

export function step(key: string, index: number, count: number): number | null {
  const move = MOVES[key];
  return move && count > 0 ? move(index, count - 1) : null;
}

// The windowed list's indexes, plus the focused and the selected passage, so focus is never on a removed node.
export function keep(indexes: readonly number[], extra: readonly (number | null)[], count: number): number[] {
  const wanted = extra.filter((index): index is number => index !== null && index >= 0 && index < count);
  return [...new Set([...indexes, ...wanted])].sort((a, b) => a - b);
}
