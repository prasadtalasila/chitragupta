# 🏷 Chitragupta

Status: **reference.**

A divine record keeper who keeps the ledger of deeds and audits souls against it.

## 🪶 The figure

Chitragupta is the registrar of the Hindu cosmos: the deity who
maintains the complete record of every action of every being, from
birth to death. When a soul arrives in Yama's court, Chitragupta
produces the itemised account, and judgment is passed on the strength
of it.

He is depicted holding a pen (*lekhani*), an inkpot, and the ledger
itself. His name is usually parsed as *chitra* + *gupta*: "the one in
whom all the records reside, kept safe."

## 💡 Why the name fits this project

1. **The ledger is the whole identity.** Other knowledge deities
   preside over learning broadly; Chitragupta *is* his ledger. This
   project's centre is `content/ledger.sqlite`, a complete record, one
   row per citekey, of what exists and what state it is in.

2. **He records; he never composes.** No entry in his book was
   invented. Here a citekey exists in the record only because a real
   parse of a real PDF put it there, and the pipeline never invents or
   renames one.

3. **Judgment happens against the record.** In Yama's court the book
   wins. `draft gate` likewise checks a draft's citekeys against the
   ledger, and a `FAIL` is final.

4. **The audit is incorruptible.** The record cannot be argued with or
   flattered. A hook or plugin runs the gate after every write an
   agent's file tools make under `content/drafts/`, and `draft render`
   runs it again before any document is produced, so citing real papers
   does not depend on anyone remembering to be honest.

5. **Evidence, quoted.** In the stories the deeds are read out. `review
   provenance` does the same: it quotes the passage in each cited source
   that supports the claim.
