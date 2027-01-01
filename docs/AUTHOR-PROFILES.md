# 🖋 Author profiles

Status: **how-to.**

An **author profile** is a named way of writing. It is not a person: it is a
choice of techniques from a catalogue, such as "let a plausible attempt fail,
then repair it". From a profile and a genre, chitragupta prints an **author
card**, the short text that a drafting agent can follow.

No drafting skill reads a profile by itself yet. To use one today, print its card
and give it to your agent with your request.

The writing standards and the genre always win over a profile, and so does the
reader. With no profile, nothing changes.

## 🧾 The samples

Six come with chitragupta. Each mixes techniques from several books and is
read-only:

```console
$ chitragupta profile author list
build-and-repair  sample  Build and repair: Start with the plainest version, see what it cannot do, and add only that.  [textbook-chapter]
claim-and-rival  sample  Claim and rival: Defend a claim, and hear its strongest rival fairly.  [textbook-chapter, thesis-chapter, deep-research]
plain-guide  sample  Plain guide: Everyday comparisons, numbers one can picture, and gentle pacing.  [textbook-chapter, survey, thesis-chapter, deep-research]
principle-then-product  sample  Principle, then product: The idea first, with no product in it, then the real systems.  [textbook-chapter, thesis-chapter]
rule-and-practice  sample  Rule and practice: A case, the rule it shows, a worked example, then a task.  [textbook-chapter]
try-and-see  sample  Try and see: Do one step, look at what happened, then learn what it means.  [tutorial]
```

Three of them have been tried, each on one chapter and with one reader. That is
little evidence, so judge a profile by the chapter you get.

## 🃏 Step 1: print a card

```bash
chitragupta profile author card rule-and-practice --genre textbook-chapter
```

The card gives the order of the chapter and of a section, about three core
choices with a check for each, choices to use only where a passage needs them,
and what to avoid. It names which standards a choice can strain, and what only
you can supply, such as an opinion. What the genre itself demands is left to the
genre's own rules. A profile gives no card for a genre it does not list.

The card is nothing but the combination that the profile makes, so another
combination gives another card. In the order, a note of yours stands in brackets
beside its step.

## ✍ Step 2: make one your own

```bash
chitragupta profile author copy rule-and-practice my-way
```

Your copy is `content/profiles/writing/my-way.toml`. Open it in any editor:

```toml
title = "My way"
summary = "A case, the rule it shows, then a task."
genres = ["textbook-chapter"]
never_say = ["case", "rule"]

[shape.textbook-chapter]
chapter_order = ["CA2", "sections", "CA8", "CA9"]
section_order = ["EG1", "SA5", "EX14"]

[[prefers]]
id = "EG1"
where = "section"
core = true
note = "Use small numbers."

[[avoids]]
id = "WE10"
note = "Stay with the chapter's own example."
```

| Key | Holds |
| --- | --- |
| `title`, `summary` | its name on screen, and its idea in a sentence |
| `genres` | the genres it suits: `survey`, `thesis-chapter`, `textbook-chapter`, `tutorial`, `deep-research` |
| `[[prefers]]` | one technique each: its `id`, and if you like `where` (`chapter`, `section` or `anywhere`), `core` and a `note` of your own. At most 5 are core, and at most 25 in all |
| `[[avoids]]` | one technique each: its `id`, and if you like a `note` on what to do instead |
| `[shape.<genre>]` | the order. Combine your own from technique ids: `chapter_order`, where `sections` stands for the sections, and `section_order`. Or take ready-made shapes: `chapter` for one `CS` shape and `sections` for up to two `SS` shapes. Leave it out to keep the genre's own order |
| `never_say` | words of the method that must not turn up as labels in the text |
| `basis` | where the profile comes from |

`title`, `summary`, `genres` and one `[[prefers]]` are required.

## 🔎 Step 3: find techniques

```bash
chitragupta profile technique list --genre survey
chitragupta profile technique show WE1
```

`list` leaves out what the genre forbids. `show` gives a technique's check, what
it needs from you, and the genres that demand or forbid it. The whole catalogue,
with the books that show each technique, is in [the technical
repertoire](https://github.com/prasadtalasila/chitragupta/blob/main/docs/communication-model/technical-repertoire/README.md).

## ✅ Step 4: check it

```console
$ chitragupta profile author check my-way
The author profile my-way has no problems.
```

A profile with a problem gives no card. The check names the key or the id, and
says why: a technique that one of your genres forbids, a shape that does not suit
its genre, or an id that is no longer in the catalogue after an upgrade.

## ➕ A technique of your own

Write it in `content/profiles/writing/techniques.toml`. Its id starts with `X-`,
so no later upgrade can take the same one:

```toml
[X-opening-riddle]
name = "Open on a riddle"
does = "Ask something the reader cannot answer yet"
check = "The chapter answers it by name"
```

Your profiles can then choose `X-opening-riddle`. Only the project's rules can
say that a genre demands a technique, so `must` is refused here. An upgrade never
touches `content/profiles/`.
