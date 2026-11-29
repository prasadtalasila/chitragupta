# issue-assets/optimise-release-files

The script and raw numbers behind the measurements in the "Optimise the release files" issue.

`measure/run.py <repo> <scratch>` needs `pyoxipng` in a venv at `<scratch>/opt/v`, `svgo` 4.1.0 and `gifsicle` 1.92
under `<scratch>/opt/npm`, and the published `chitragupta-cli` 7.3.0 sdist at `<scratch>/whl/dl/sdist.tar.gz`.
`measure/out.json` is its output from 2026-11-29. Sizes are bytes; SVG sizes are given raw and zlib-6 compressed,
because a wheel compresses them.
