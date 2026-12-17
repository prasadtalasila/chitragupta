// The core's refusal ends with a count and the outline's full path; the screen shows the problems alone.
export function specProblems(message: string): string[] {
  const found = message.split("\n").filter((line) => line.startsWith("[spec] "));
  return found.length ? found : [message];
}
