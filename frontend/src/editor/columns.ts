export interface Span {
  from: number;
  to: number;
}

export function lineStarts(text: string): number[] {
  const starts = [0];
  for (let at = text.indexOf("\n"); at !== -1; at = text.indexOf("\n", at + 1)) starts.push(at + 1);
  return starts;
}

// Vale's columns count code points from 1 and the editor counts UTF-16 units from 0: an astral character is one
// column and two units.
function unitOffset(line: string, column: number): number {
  let units = 0;
  let points = 1;
  for (const char of line) {
    if (points === column) return units;
    units += char.length;
    points += 1;
  }
  return units;
}

// `endColumn` is inclusive, as Vale's span is.
export function columnSpan(text: string, starts: readonly number[], line: number, column: number, endColumn: number): Span | null {
  const start = starts[line - 1];
  if (start === undefined) return null;
  const end = starts[line] === undefined ? text.length : starts[line] - 1;
  const content = text.slice(start, end);
  return { from: start + unitOffset(content, column), to: start + unitOffset(content, endColumn + 1) };
}
