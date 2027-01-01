# Reader profiles and cards

Status: **sample.** The `profile` and `review reader` commands, the
writing and revising skills and the webapp's Profiles screen read the
cards. Nothing reads the profiles.

A **reader profile** records what one kind of reader already holds on a
subject, at one of two grades: *works with* or *knows of*. It is the reader
half of the [communication model](../COMMUNICATION-MODEL.md).

A **reader card** is a one-page Markdown file made from a profile, with fixed
headings: what the reader uses freely, what needs a reminder, what needs an
explanation, and where to start. The six sample cards ship with the package.

**Written for** authors who want to know where the sample cards come from.
To make a card and have a draft read with it, see
[PROFILES.md](../../PROFILES.md).

## Where to look

| Reader | Profile | Card |
| --- | --- | --- |
| Electronics and communication engineering (ECE) | [ece.md](profiles/ece.md) | [ece.md](https://github.com/prasadtalasila/chitragupta/blob/main/assets/profiles/readers/cards/ece.md) |
| Mechanical engineering (ME) | [me.md](profiles/me.md) | [me.md](https://github.com/prasadtalasila/chitragupta/blob/main/assets/profiles/readers/cards/me.md) |
| Software engineering fundamentals (CS) | not published here | [cs.md](https://github.com/prasadtalasila/chitragupta/blob/main/assets/profiles/readers/cards/cs.md) |
| ECE and ME together | – | [ece-me.md](https://github.com/prasadtalasila/chitragupta/blob/main/assets/profiles/readers/cards/ece-me.md) |
| ECE and CS together | – | [ece-cs.md](https://github.com/prasadtalasila/chitragupta/blob/main/assets/profiles/readers/cards/ece-cs.md) |
| ECE, ME and CS together | – | [ece-me-cs.md](https://github.com/prasadtalasila/chitragupta/blob/main/assets/profiles/readers/cards/ece-me-cs.md) |

Where the profiles and cards come from, and the rights in each source, are in
[REFERENCES.md](REFERENCES.md). The cards themselves carry no references.

## How a shared card is made

| Part of the card | What it holds |
| --- | --- |
| Use freely | only what *every* one of these graduates works with |
| Remind in one clause | what all of them have met, and at least one only knows of |
| Explain at first use | what is new to *any* of them |

The more readers a card covers, the less it can assume. A chapter that
satisfies the shared card should suit each of its readers.

## Using a card on another book

The sample cards were written for a book on digital twins. Three parts
belong to that book: the starting points, the wrong beliefs, and the
terms to explain. The rest of the card can stay.

## How far to trust this

- **The grades are proposals.** They follow the verbs of a syllabus, not a
  test of real graduates.
- **The ECE, ME, CS and ECE-ME cards were each tried on seven chapters**, one
  language model run for each chapter, with the instructions that then ended
  each card.
- **The ECE-CS and ECE-ME-CS cards have not been tried.**
- **No person who fits a profile has checked it.**
