// The core's own limits (`core/draft/actions.py`), counted here in UTF-16 units and so never looser.
export const MAX_NAME = 24;
export const MAX_INSTRUCTION = 500;

export function takenBy(name: string): string {
  return `There is already an action called “${name.trim()}”. Choose another name.`;
}
