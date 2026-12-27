export interface MenuAction {
  id: string;
  label: string;
  // The name of the row's own menu that holds this action and those after it.
  heading?: string;
  // The last action under that name: a rule parts it from the tools after it.
  last?: boolean;
  // A rule parts it from the tools before it.
  apart?: boolean;
  mark?: { icon: string; words: string } | null;
  pressed?: boolean;
  disabled?: boolean;
  title?: string;
  note?: string | null;
  // The id of a line on the page that already says why it is off.
  said?: string;
  // An action without one opens the menu's form.
  run?: () => void;
}
