# 🐳 Docker: how these images are built and verified

This page says how the two images (`docker/Dockerfile`, the toolchain
image; `docker/Dockerfile.claude`, the agent image) are verified before a
release, for someone changing either Dockerfile. Building and running
them is in [DOCKER.md](DOCKER.md).

What CI does and does not build:

| Image | Built by CI | Run by CI |
| --- | --- | --- |
| `docker/Dockerfile` | **Yes**: `ci.yml`'s `docker-build` job runs `docker build --build-arg TORCH_VARIANT=cpu` on every push and PR | No. It builds and is thrown away; nothing execs into it |
| `docker/Dockerfile.claude` | No; no workflow builds it | No |

So a break in the toolchain image's *build* is caught automatically. A
break in what it does at runtime is not, and neither is any break in the
agent image. The only other automated check that runs on this directory is
the `lint` job's `shellcheck`, over `entrypoint.sh` and `rc-daemon.sh`.

Because CI only builds the `cpu` variant, the toolchain image is also
verified by hand: `docker build` with both `TORCH_VARIANT` values, and
each image's `/opt/venv` confirmed to import
`sentence_transformers`/`chromadb`/`bertopic`/`docling`/`torch`
correctly. Re-verify after changing `docker/Dockerfile`,
`scripts/install_full_pipeline.sh`, or `uv.lock`. The agent image has
its own hand-run checks, under
["Verify the container"](DOCKER.md#-verify-the-container).

The base image is Ubuntu 26.04 LTS with its Python 3.14. The `test`
job's Linux leg runs on `ubuntu-26.04` with the runner's own Python
3.14, and the `docker-build` job installs `uv.lock` inside the image
too, so a re-lock that picks a package with no cp314 wheel fails in CI
instead of on a user's machine. The comment on `pyproject.toml`'s
`[tool.uv]` table explains how that can happen, and
[docs/UV-MIGRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/UV-MIGRATION.md)
has the measurements.

## 🧪 Running the test suite inside the toolchain container

This checks that a change to `docker/Dockerfile` or
`scripts/install_full_pipeline.sh` also resolves the dev dependencies.
From a shell in the container, with the checkout mounted and its
`config.toml` in place:

```bash
SKIP_VENV=1 bash scripts/install_full_pipeline.sh dev-deps
python -m pytest -n auto --cov --cov-report=term-missing
```
