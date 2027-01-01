# chitragupta-importer

[![PyPI](https://img.shields.io/pypi/v/chitragupta-importer)](https://pypi.org/project/chitragupta-importer/)

Import papers from Zotero, a BibTeX file or a folder of PDFs for
[chitragupta](https://github.com/prasadtalasila/chitragupta).

Writes a `papers/` directory with one bibliography, one PDF per paper and a
citation network. Your own files are only read.

## Installation

Needs Python 3.12 or later. With [uv](https://docs.astral.sh/uv/):

```bash
uv tool install chitragupta-importer          # zotero, bib and network
uv tool install 'chitragupta-importer[pdf]'   # the same, and pdfs
```

The `pdf` extra adds PyMuPDF, under the
[AGPL-3.0 or a commercial licence](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright),
unlike this MIT project.

## Quick Start

`bib` and `network` need a free [OpenAlex API key](https://openalex.org/settings/api).
Never commit it.

```bash
export OPENALEX_API_KEY=your_key
```

Import from one or more sources, then build the network:

```bash
chitragupta-importer zotero --data-dir ~/Zotero --out papers
chitragupta-importer bib --bib refs.bib --out papers
chitragupta-importer pdfs --pdf-dir pdfs --out papers   # needs the pdf extra
chitragupta-importer network --out papers
```

> **Try it first:** the import commands take `--dry-run`, which writes nothing.

## Commands

### zotero - Import your Zotero library

```bash
chitragupta-importer zotero --data-dir DIR --out DIR
    [--bootstrap FILE] [--merge-duplicates] [--dry-run]
```

Imports the items with a PDF from your personal library, not group libraries.
Zotero shows its data directory under Settings > Advanced > Files and Folders.

- `--bootstrap` keeps the citekeys of an older bibliography that your drafts
  cite. Use it in the first run only.
- `--merge-duplicates` merges items with the same type and title that share a
  DOI, a URL or a PDF. Without it, a run that finds duplicates lists them and
  stops.

```bash
chitragupta-importer zotero --data-dir ~/Zotero --out papers \
    --bootstrap old.bib --merge-duplicates
```

### bib - Import a BibTeX file

```bash
chitragupta-importer bib --bib FILE --out DIR [--pdf-dir DIR] [--dry-run]
```

Fills gaps in each entry from OpenAlex and downloads its PDF from OpenAlex or
arXiv. The summary lists entries left out for lack of a PDF, and anything to
check, such as citekeys to change in your drafts by hand.

> **Cost and time:** a PDF from OpenAlex costs $0.01 and a title search $0.001,
> out of a free $1 a day. A dry run still pays for searches. Downloads are 10
> seconds apart. If a run stops, run it again to resume.

To use your own PDFs first, put them in one folder and name each in its entry, as
in `file = {smith-tides.pdf}`:

```bash
chitragupta-importer bib --bib refs.bib --pdf-dir pdfs --out papers
```

> **Untrusted `.bib` files:** `file` may only name a PDF directly inside the
> folder; paths, links and hidden files are refused. An entry can still name the
> wrong PDF, so keep only papers there and check the summary. For a Zotero
> export, cut the paths to file names.

See [`bib-files/`](https://github.com/prasadtalasila/chitragupta-importer/tree/main/bib-files)
for examples.

### pdfs - Add a folder of PDFs

```bash
chitragupta-importer pdfs --pdf-dir DIR --out DIR [--timeout SECONDS] [--dry-run]
```

For PDFs without a `.bib` file; uses no network. A PDF that takes longer than
`--timeout` (15 seconds) to read is left out. One with the same file, DOI, arXiv
ID or title as an existing entry is skipped; the summary lists both, since a
different document can have the same title.

> **Check the entries:** details come from the PDF's metadata and first page, and
> are often missing or wrong. Correct them in `papers/bibliography.bib`; later
> runs keep your changes.

### network - Build a citation network

```bash
chitragupta-importer network --out DIR [--max-cited N] [--max-citing N]
    [--max-newest-citing N] [--max-citing-per-paper N] [--min-links N]
    [--request-interval SECONDS] [--refresh] [--mailto ADDRESS]
```

Links your papers to those they cite and those that cite them.

| Option | Default | Meaning |
| :--- | ---: | :--- |
| `--max-cited` | 50 | Outside papers cited by yours |
| `--max-citing` | 50 | Outside papers citing yours |
| `--max-newest-citing` | 20 | Newest papers citing yours, as well |
| `--max-citing-per-paper` | 50 | Citing papers fetched per paper |
| `--min-links` | 3 | Links to your papers an outside paper needs |
| `--request-interval` | 1 | Seconds between requests |
| `--refresh` | off | Ignore saved responses |
| `--mailto` | none | Contact address for OpenAlex |

> **Cost:** about $0.10 to $0.20 for 600 papers, plus $0.001 per title search.
> Later builds reuse saved responses.

If a paper is not found, add its DOI in Zotero and import again, or add a line
`<citekey><TAB><work ID>` to `openalex.lock`.

## Combining sources

The import commands can update the same `papers/`, in any order. Zotero wins when
it and another source have the same paper. `bib` and `pdfs` never remove an entry;
delete it from `papers/bibliography.bib` and from its source.

## Output

```text
papers/
├── bibliography.bib       one entry per paper
├── files/<citekey>.pdf    the PDF of each paper
├── citekeys.lock          the citekey of each paper
├── collections.lock       the short name of each Zotero collection
├── renames.lock           old citekeys and their replacements
├── merges.lock            duplicates found only through an old entry's URL
├── pdfs.lock              source and SHA-256 of each PDF from bib or pdfs
├── citation-network.gexf  the citation network
├── openalex.lock          the OpenAlex work ID of each paper
└── .openalex-cache/       saved OpenAlex responses
```

> **Keep the lock files:** later runs need them to give each paper the same
> citekey.

New citekeys look like `ostrander_calib_2024`. When one is replaced, chitragupta
uses the recorded rename to update your drafts.

## Redistribution and licensing

Each PDF keeps its own copyright; finding it at OpenAlex or arXiv does not give
you the right to share it. It may be a preprint, with other text and page numbers
than the version you cite.

## License

[MIT](https://github.com/prasadtalasila/chitragupta-importer/blob/main/LICENSE)
