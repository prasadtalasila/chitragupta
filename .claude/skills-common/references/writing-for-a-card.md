# Writing for the reader on a card

Read this when the step that sent you here says so. It holds for the text
you write, and for the text you judge. Paths here are from the project
root.

1. **Read the header of the draft's `scope.md`.** If it has no `- card:`
   line, or says `- genre: digest`, stop here and go on as your skill says.
2. **Read the card that line names:**

   ```bash
   python -m chitragupta.profile card check <name>
   python -m chitragupta.profile card show <name>
   ```

   If the check finds no such card, or a problem in it, the card cannot be
   used: say so in one line, and go on with `## Reader` in `scope.md`.
3. **Follow each part of the card:**

   | On the card | In the text |
   | --- | --- |
   | `## Use freely` | use the term, and do not explain it; an acronym is still expanded once, at its first use |
   | `## Remind in one clause` | one clause at its first use in the draft |
   | `## Explain at first use` | an explanation at its first use in the draft |
   | `## Say which meaning is intended` | say which meaning it has here |
   | `## Start from` | begin an explanation from one of these cases |
   | `## Wrong beliefs` | where the text touches one, state what is right, and why |
   | `## By chapter` | use the entry that fits this draft, and pass over the rest |

   The words in the `###` parts under `## Reader` in `scope.md` are known
   too: use them freely. A word marked `(in another sense)` is known only as
   its sentence there uses it.
4. **Know which comes first.** The genre's rules, those on sources
   included, come before the card and `## Reader`. The card says which
   terms are known; `## Reader` says what is special to this draft. A
   writing profile comes after both.
5. **Never edit the `- card:` line**: the user changes it. If they ask for
   another reader, have them change it first, on the draft's Scope page in
   the webapp or in a terminal. Never look for a book that the draft belongs
   to.
