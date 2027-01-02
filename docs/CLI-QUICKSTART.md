# 🚀 Quickstart on the command line

Status: **how-to.**

The commands a first run uses, in order.
[Every command and flag](CLI.md#-every-command-and-flag) is the
exhaustive reference.

## ⌨ The full first run, step by step

With `.venv-full/bin/activate` sourced (see
[Installing](CLI.md#-installing)):

```bash
# 1. Install, and get a project directory -- see CLI.md, "Installing".

# 2. Export your library to BibTeX at papers/bibliography.bib (gitignored,
#    so no install path populates it). See "Filling papers/" below.
mkdir -p papers && cp /path/to/your/exported-library.bib papers/bibliography.bib

# 3. Your config: `chitragupta init` created it, and in a git checkout
#    the install script did. See CONFIG.md.

# 4. Sync the corpus. Needs the venv; only one sync (or enrichment run)
#    can write at a time -- a second one exits 2 at once.
chitragupta corpus sync

# 5. Inspect what it found. Read-only, takes no lock, needs no venv.
chitragupta corpus ledger
# chitragupta corpus ledger --status parse_failed
# chitragupta corpus ledger --citekey talasila_composable_2025

# 5b. Optional: name your topics in content/seed_topics.toml and see
#     which papers match each.
# chitragupta enrich --stages seed-topics
chitragupta corpus topics

# 6. Optional: the enrichment layer. Nothing below needs it --
#    RETRIEVAL.md says which stage is worth your time.
chitragupta enrich --stages docling,embed

# 7. Search the corpus the way a skill does. Read-only.
chitragupta draft retrieve search "digital twin composability" --k 15
chitragupta draft retrieve evidence "calibration" --citekey talasila_composable_2025

# 8. In your coding agent (Claude Code, Codex or OpenCode), ask for a draft, e.g.:
#    "write a survey section on digital twin composability"
#    "draft a thesis chapter on runtime verification for autonomous robots"
# The matching skill runs its own gate -> references -> render chain and
# writes a dossier beside the draft. LLM-AGENTS.md has each agent's setup.

# 9. Re-run that chain by hand (no venv needed). `render` runs the gate
#    first and refuses a draft citing a key the ledger does not hold.
chitragupta draft gate content/drafts/<slug>.md
chitragupta draft references content/drafts/<slug>.md
chitragupta draft render content/drafts/<slug>.md --format pdf

# 10. Read and maintain the draft's dossier.
chitragupta draft dossier list
chitragupta draft dossier status content/drafts/<slug>.md --steps   # the genre's steps as a checklist
chitragupta draft dossier status --all                              # after a sync
chitragupta draft dossier export <slug>

# 11. Check the draft against its sources. Review aids, not gates.
chitragupta review provenance content/drafts/<slug>.md     # what in each source supports the claim citing it
chitragupta review verbatim scan content/drafts/<slug>.md  # wording shared with any parsed source, cited or not
chitragupta review quotation content/drafts/<slug>.md      # is each quoted span really in that source?
chitragupta review agenda content/drafts/<slug>.md         # merges the draft-level aids into one worklist
chitragupta review activity --stale                        # which drafts changed since they were reviewed?
```

Two commands are for working *on* this repository, so only their
checkout form exists:

```bash
bash scripts/install_full_pipeline.sh dev-deps   # pytest, pytest-cov, actionlint and the git hooks
python -m pytest                                 # the suite itself

python3 scripts/release.py                       # bundles release/chitragupta-<version>.zip
```

## 📤 Filling `papers/`

[chitragupta-importer](IMPORT-CORPUS.md) fills `papers/` from Zotero, a
BibTeX file or a folder of PDFs, and is the recommended way: it keeps
citekeys stable and carries your collections over.

Zotero's own exporter works too (its
[export documentation](https://www.zotero.org/support/kb/exporting)
covers the general feature):

1. Right-click the collection you want (or use **File -> Export Library**
   for everything) -> **Export Collection...** / **Export Library...**.
2. Format: **BibTeX**. Check **Export Files**; without it you get
   metadata only and no text to parse.
3. Save it as `bibliography` directly inside the project's `papers/`
   directory. Zotero writes `papers/bibliography.bib` plus a **companion
   folder** (`papers/bibliography/`, `files/<id>/<name>.pdf` inside) for
   every attachment. Each entry's `file` field encodes that folder's name
   as a literal relative path.
4. **Don't rename or move that companion folder afterward.** The paths
   break: `sync` counts the entries as "without a PDF attachment", with the
   reason `PDF path no longer exists on disk`, and exits 3.
5. Run `chitragupta corpus sync`.

The one field chitragupta needs beyond the usual is `file`, with a path
relative to the bib file. The sample project's first entry:

```bibtex
@article{sample_dt_overview_2024,
  title   = {Digital Twins: Definitions, Distinctions, and a Short Taxonomy},
  author  = {Author, A. and Builder, B.},
  journal = {Synthetic Sample Papers},
  year    = {2024},
  volume  = {1},
  pages   = {1--5},
  file    = {Full Text PDF:files/sample_dt_overview_2024.pdf:application/pdf}
}
```

On Windows, Zotero and Better BibTeX escape the drive colon, every
backslash (`C\:\\Users\\...`) and a `;` in a file name (`\;`). Sync
undoes those escapes, so there is nothing to convert by hand.

If your entries come up "without a PDF attachment", compare against the
sample project's
[`bibliography.bib`](examples/sample-project/papers/bibliography.bib), a
five-entry export of this shape with its `files/` folder beside it.
