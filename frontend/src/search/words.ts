export function marksLine(count: number): string {
  return count === 1 ? "1 match" : `${count} matches`;
}

export function stepLine(index: number | null, total: number): string {
  return index === null ? "No match in the paper" : `Match ${index + 1} of ${total} in the paper`;
}
