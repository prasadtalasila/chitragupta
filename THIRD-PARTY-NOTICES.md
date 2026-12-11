# Third-party notices

chitragupta is MIT-licensed ([LICENSE](LICENSE)). Some of the files it
ships were not written for it. This file names each of them: where it is
in this repository, where it came from, its licence and its copyright
line. The full licence text is in the file itself, in a file beside it,
or under [licenses/](licenses/).

This file and `licenses/` ship in the wheel and the sdist as licence files
(`pyproject.toml`'s `license-files`) and in the release archive.
`tests/test_third_party_notices.py` fails when a file in a vendored
location, or a file carrying another project's copyright line, is not
named here.

## The built webapp

`chitragupta webapp` serves a page built from `frontend/` into
`assets/webapp/app/`, and the build bundles npm packages. Their names,
versions, licences and licence texts are in
`assets/webapp/app/THIRD-PARTY-LICENSES.txt`, which the build writes
beside the page and the server serves at `/THIRD-PARTY-LICENSES.txt`.
The build fails on a bundled package whose licence is not MIT, ISC,
BSD-2-Clause, BSD-3-Clause or Apache-2.0.

The file names the `@vue/*` packages and not `vue`. The `vue` package
only re-exports them, so the bundler drops its module and none of its
code ships.

## cytoscape.js

The webapp's topic view bundles the npm package `cytoscape@3.34.2`,
pinned in `frontend/package.json` (MIT; Copyright (c) 2016-2026, The
Cytoscape Consortium). The build lists it, with its licence text, in
`assets/webapp/app/THIRD-PARTY-LICENSES.txt` like every other bundled
package.

## markdown-it and KaTeX

The webapp's Read view bundles the npm packages `markdown-it@15.0.3`
(MIT), with its dependencies `entities` (BSD-2-Clause), `linkify-it`,
`mdurl`, `punycode.js` and `uc.micro` (MIT), and `katex@0.19.1` (MIT),
both pinned in `frontend/package.json`. They load on the first Read,
never in the initial JS. KaTeX writes MathML only, so none of its fonts
or style sheets ship. The build lists each, with its licence text, in
`assets/webapp/app/THIRD-PARTY-LICENSES.txt` like every other bundled
package.

## pdf.js

The Render step's PDF viewer bundles the npm package `pdfjs-dist@6.5.438`
(Apache-2.0; Copyright Mozilla Foundation), pinned in
`frontend/package.json`. It loads the first time a PDF is viewed, never in
the initial JS, and the build lists it, with its licence text, in
`assets/webapp/app/THIRD-PARTY-LICENSES.txt`. The build also copies, from
the same package, its worker; its JavaScript image decoders
`openjpeg_nowasm_fallback.js` (OpenJPEG, BSD-2-Clause) and
`jbig2_nowasm_fallback.js` (PDFium, BSD-3-Clause), with their licence files
beside them in `assets/webapp/app/pdfjs/wasm/`; and its colour profile
(CC0-1.0) in `assets/webapp/app/pdfjs/iccs/`. None of its WebAssembly,
character maps or standard fonts ship.

## IEEE citation style

- **Where:** `assets/csl/ieee.csl`
- **Upstream:** the Citation Style Language styles repository,
  <https://github.com/citation-style-language/styles>, file `ieee.csl`
- **Version:** "IEEE Reference Guide version 11.29.2023", updated
  2024-03-27T11:41:27+00:00, sha256
  `b4c7619fc16c45a31e4cc3271eab94ffe83192d3b4c7fc729470a3b459448de3`
- **Licence:** Creative Commons Attribution-ShareAlike 3.0,
  <http://creativecommons.org/licenses/by-sa/3.0/>
- **Authors:** Michael Berkowitz, and the contributors the style names in
  its `<info>` element.
- **Licence text:** the style's own `<rights>` element names the licence
  and its URI. The file is shipped unchanged. At render time chitragupta
  adds one attribute to a temporary copy, which is not distributed
  ([assets/csl/README.md](assets/csl/README.md)).

## Vale style rules

- **Where:** `assets/vale/styles/proselint/`,
  `assets/vale/styles/ai-tells/`, `assets/vale/styles/Journals/`,
  `assets/vale/styles/PLOS/`, `assets/vale/styles/Microsoft/`
- **Licence text:** each directory's `LICENSE`, and for `Journals/` and
  `PLOS/` the package's `NOTICE`, copied unchanged from the release below.
  [assets/vale/README.md](assets/vale/README.md) records the pins and
  `assets/vale/VENDORED.sha256` the hash of every file.

| Directory | Upstream | Release | Licence | Copyright |
| --- | --- | --- | --- | --- |
| `proselint/` | <https://github.com/vale-cli/proselint> | v0.3.4 | BSD-3-Clause | Copyright (c) 2019, errata.ai |
| `ai-tells/` | <https://github.com/tbhb/vale-ai-tells> | v1.37.0 | MIT | Copyright (c) 2025-2026 Tony Burns |
| `Journals/`, `PLOS/` | <https://github.com/jdkato/journals> | v0.1.0 | MIT | Copyright (c) 2026 Joseph Kato |
| `Microsoft/` | <https://github.com/errata-ai/Microsoft> | v0.15.2 | MIT | Copyright (c) 2018 - 2019 Joseph Kato |

## humanizer phrase lists

- **Where:** `assets/vale/styles/chitragupta/`. The rules in this
  directory are written for chitragupta. The phrase lists of seven of
  them (`BorrowedAuthority.yml`, `DeepSaying.yml`, `Inflated.yml`,
  `KnowledgeLimit.yml`, `PlainVerbs.yml`, `RunUp.yml` and
  `Strawman.yml`) are drawn from humanizer.
- **Upstream:** <https://github.com/blader/humanizer>
- **Version:** 4.0.0
- **Licence:** MIT
- **Copyright:** Copyright (c) 2025 Siqi Chen
- **Licence text:** `assets/vale/styles/chitragupta/LICENSE-humanizer`

## bibtexparser 1.x LaTeX decoding

- **Where:** `chitragupta/core/corpus/bib_latex.py`,
  `chitragupta/core/corpus/bib_latex_table.json`
- **Upstream:** <https://github.com/sciunto-org/python-bibtexparser>,
  `bibtexparser/latexenc.py`. The JSON file holds that module's three
  replacement tables, and `bib_latex.py` restates its decoding rules.
- **Version:** 1.4.4
- **Licence:** upstream offers LGPL-3.0 or a BSD-style licence, at the
  recipient's choice. chitragupta uses it under the BSD-style licence.
- **Copyright:** Copyright (c) 2012-2018, François Boulogne and the
  python-bibtexparser contributors
- **Licence text:** [licenses/bibtexparser-1.4.4.txt](licenses/bibtexparser-1.4.4.txt),
  the BSD-style half of upstream's `COPYING`, verbatim.

## bibserver's Unicode-to-LaTeX table

- **Where:** `chitragupta/core/corpus/bib_latex_table.json`, its
  `unicode_to_latex` table
- **Upstream:** <https://github.com/rufuspollock-okfn/bibserver> (formerly
  `okfn/bibserver`), `parserscrapers_plugins/bibtex.py`.
  bibtexparser's `latexenc.py` names it as its original source, and 2,156
  of the table's 2,344 LaTeX forms appear in that file.
- **Version:** not recorded upstream. Compared against commit
  `96ab295e9f11a2d29ffabd60b0058ca7a1ec0f7c`.
- **Licence:** MIT
- **Copyright:** Copyright (c) 2011 Open Knowledge Foundation
- **Licence text:** [licenses/bibserver.txt](licenses/bibserver.txt)

## claude-storm

- **Where:** `.claude/agents/deep-research-interviewer.md`,
  `.claude/agents/deep-research-writer.md`,
  `.claude/skills/deep-research/`, `.agents/skills/deep-research/`,
  `.opencode/skills/deep-research-opencode/`
- **Upstream:** <https://github.com/hadufer/claude-storm>, its
  `agents/storm-researcher.md`, `agents/storm-writer.md` and
  `skills/storm/`. The deep-research skill and its two agents adapt its
  method and are written for a closed corpus;
  [docs/INSPIRATION.md](docs/INSPIRATION.md) says what was taken.
- **Version:** the commit adapted from is not recorded.
- **Licence:** MIT
- **Copyright:** Copyright (c) 2026 Hassan Dufer
- **Licence text:** [licenses/claude-storm.txt](licenses/claude-storm.txt),
  upstream's `LICENSE` verbatim, including its note on Stanford OVAL's
  STORM.

## Development-only npm tools

These are `frontend/` devDependencies. They run on a developer's machine
and in CI, and none of their code reaches the built page, the wheel, the
sdist or the release zip. `npm ci` fetches each with its own licence.
The build's licence check sees only what it bundles, so a tool whose
licence is outside that check's list, or that generates code the page
runs, is named here:

- `json-schema-to-typescript` 16.0.0,
  <https://github.com/bcherny/json-schema-to-typescript>, MIT. It writes
  the TypeScript types in `frontend/src/api/generated/` from
  `assets/schemas/`.
- `ajv` 8.20.0, <https://github.com/ajv-validator/ajv>, MIT. It writes
  the standalone validators beside those types. The generated code
  imports nothing from Ajv, so no Ajv module is bundled.
- `argparse` 3.0.4 and 2.0.1, <https://github.com/nodeca/argparse>,
  PSF-2.0 (2.0.1 names it by its older identifier, Python-2.0).
  `json-schema-to-typescript` pulls both in through `js-yaml`.
- `yaml` 2.9.1, <https://github.com/eemeli/yaml>, ISC. The build reads
  `mkdocs.yml` with `yaml` and converts each page of its nav with
  `markdown-it`, which the Read view also bundles (above), into the
  HTML fragments the Help sheet shows, under `assets/webapp/app/help/`.
  No module of `yaml` is bundled.
- `axe-core` 4.14.1, <https://github.com/dequelabs/axe-core>, MPL-2.0.
  The end-to-end test reads it from `node_modules/` and runs it in the
  browser to check accessibility. It is never imported by the page, and
  the build's licence check would refuse it if it were bundled.

## Fetched at install time, not shipped

`scripts/install_full_pipeline.sh` downloads these onto the user's
machine. chitragupta does not redistribute them, and each arrives with its
own licence:

- the Vale binary, <https://github.com/vale-cli/vale>, MIT;
- the STIX Two fonts, <https://github.com/stipub/stixfonts>, SIL Open Font
  License 1.1;
- the Python packages of `pyproject.toml`'s dependencies and extras, each
  with its licence in its own `.dist-info` directory.
