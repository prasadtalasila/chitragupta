"""The outline skeleton `spec init` writes."""

# `str.replace`, not `str.format`: every `{#id}` would read as a field.
TEMPLATE = """# {title}

<!-- The outline this book is generated from. Planned top-down; generated
     bottom-up, one chapter at a time. Every part, chapter and section
     needs an explicit `{#id}` -- ids are what units, cross-references and
     registries resolve against, so they must survive a reworded heading.

     `- author:` is the name on the title and copyright pages. The parts
     `front`, `appendices` and `back` are reserved, and so are the six
     pages under `back`, which the assembler generates: delete a line to
     drop a page, or move it under `front` (not the index, which prints
     last, nor the Solutions page). content/specs/<book>/index.toml tunes the index.

     `- solutions:` is where exercise solutions print: `back-matter` (the
     default) in the Solutions page, which stays directly before the
     index; `chapter-end` in each chapter; `none` nowhere. With either of
     the last two, delete the Solutions page.

     Approve it with `python -m chitragupta.draft spec sign <book>` once it says
     what you want written. Nothing generates prose from an unsigned
     outline. -->

{author}- solutions: back-matter
- reader: who this book is for, and what they already know
- scope: what it covers, and what it deliberately leaves out

## Front matter {#front}

### Preface {#preface}

Why this book exists and who it is for. You write this page yourself.

## Part title {#part-i}

### Chapter title {#ch-1}

#### First section {#sec-1}

What this section must establish, and what it leaves to another.

## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Figures {#figures}

### List of Tables {#tables}

### Solutions to selected exercises {#solutions}

### Index {#index}
"""
