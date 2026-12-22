# 🐳 Running with Docker

There are two images, for two different jobs:

| File | What it is | Size | Needs a checkout |
| --- | --- | --- | --- |
| `docker/Dockerfile` | The **toolchain image**: TeX Live, Pandoc, uv and torch on Ubuntu 26.04 LTS / Python 3.14, for hosts where you don't hold root. Mount your checkout, get a shell with everything resolved. | 5.09GB (cpu) / 11.6GB (gpu, measured on an earlier base image) | Yes: it is the checkout you mount and work in |
| `docker/Dockerfile.claude` | The **agent image**: Node, Claude Code, and the published `chitragupta-cli` package, driven by `docker/docker-compose.yml` as a long-lived `claude remote-control` host. You add the toolchain at runtime with `chitragupta install`. | ~2.5GB | No, it installs from PyPI |

Nothing in the toolchain image is Docker-exclusive:
`scripts/install_full_pipeline.sh` is the single install path for both
the host and the image.

**Getting `docker/` without a checkout.** Neither `chitragupta init` nor
the PyPI package carries `docker/`. Every tagged [GitHub
Release](https://github.com/prasadtalasila/chitragupta/releases) attaches
a `chitragupta-docker-<version>.zip` (`docker/` plus this page). That is
enough on its own for [the agent
image](#-the-agent-container-dockerdockerfileclaude); the toolchain image
still needs a checkout.

## 🔧 Build

```bash
docker build -t chitragupta -f docker/Dockerfile .
```

This runs `scripts/install_full_pipeline.sh` twice as separate, cached
layers: `os-deps`, then `python-deps`, which installs into `/opt/venv`.
Editing the script rebuilds both; editing `pyproject.toml`, `uv.lock`,
`README.md` or `scripts/uv-requirements.txt` rebuilds the second. The
`python-deps` layer pulls torch and Docling; expect a long first build.

### ⚖ CPU-only vs. GPU-capable: `TORCH_VARIANT`

`uv.lock` resolves to PyPI's default Linux torch wheel, which bundles the
full CUDA runtime whether or not a GPU is there. The build arg
`TORCH_VARIANT` controls which one you get:

| `TORCH_VARIANT` | Build command | Measured image size | When to use it |
| --- | --- | --- | --- |
| `gpu` (default) | `docker build -t chitragupta -f docker/Dockerfile .` | 11.6GB (earlier base image) | `docker run --gpus` deployments. No host CUDA toolkit is needed, only a matching driver |
| `cpu` | `docker build -t chitragupta -f docker/Dockerfile --build-arg TORCH_VARIANT=cpu .` | 5.09GB | Everything else. Embeddings, clustering and rendering all run on CPU |

The `cpu` variant reinstalls `torch`/`torchvision` from PyTorch's
CPU-only wheel index, at the version `uv.lock` resolved, and removes the
`nvidia-*`/`triton` packages, inside the same `RUN` as the install, so
the CUDA wheels never reach a layer. The same `RUN` purges the uv and pip
download caches: without that, the `gpu` variant measured 24.9GB.

## 🚀 Run

The image mounts the repo instead of baking it in, so the `config.toml`
the container reads is the one in *your* working copy. That file is
gitignored; create it before the first run, or every command refuses:

```bash
cp config.toml.example config.toml
```

Then mount your repo, and a volume for `content/` so it survives
container restarts:

```bash
docker run -it --rm \
    -v "$(pwd)":/workspace/chitragupta \
    -v chitragupta-content:/workspace/chitragupta/content \
    chitragupta
```

## ✅ Verify the toolchain

Inside the running container:

```bash
command -v latexmk pandoc pdftotext
python -c "import sentence_transformers, chromadb, bertopic, docling; print('enrich group OK')"
```

## 🤖 The agent container (`docker/Dockerfile.claude`)

A second, much thinner image. It hosts one long-lived `claude
remote-control` session, kept alive by `rc-daemon.sh` (see
[below](#-the-supervisor-rc-daemonsh)), with the *published*
`chitragupta-cli` package in `/opt/venv`. Rebuild it to follow a release.

The shell is **zsh with Oh My Zsh**, pinned to a commit, and `neovim` is
there for fixing config by hand. The user has passwordless `sudo`,
because `chitragupta install os-deps` needs it.

### 🧩 One environment, and why it is not `pipx`

`/opt/venv` is first on `PATH`, in login shells and zsh too, so `python`,
`pip`, `chitragupta` and `cg` are all the same environment. The hooks
depend on this: `.claude/settings.json` launches each as `python`.
Install the package into a *private* venv, as `pipx` does, and that
`python` is the system interpreter, which cannot import it, so the
citation gate blocks every draft write with "The citation gate could not
run -- this is an environment fault, not a bad citekey". Keep that in
mind if you change the image.

### 🔧 Build and run

From inside `docker/`, so that compose finds its `.env`:

```bash
cd docker
cp .env.example .env          # then edit the four CHITRAGUPTA_* variables
mkdir -p /path/to/workspace/papers   # the CHITRAGUPTA_WORKSPACE you set
docker compose up -d          # .env's COMPOSE_PROFILES picks cpu or gpu
docker exec -it chitragupta-claude bash
```

`docker/.env.example` documents every variable the compose file reads.
Do not skip that `mkdir`: the Docker daemon silently creates a missing
bind-mount source itself, owned by `root:root`, and nobody can then put a
PDF in the papers directory.

While you are changing the image, build it under a temporary tag, so that
an existing `:latest` survives a failed attempt. The build context is
`docker/`, not the repository root:

```bash
docker build -t chitragupta-claude:tmp -f docker/Dockerfile.claude \
    --build-arg CG_USER="$(id -un)" --build-arg CG_UID="$(id -u)" \
    --build-arg CG_GID="$(id -g)" docker/
```

### 🎛 Two profiles: `cpu` and `gpu`

Neither service starts without a profile: `docker compose up` with none
selected prints `no service selected`. Set `COMPOSE_PROFILES` in `.env`
(the example ships `cpu`), or name one:

```bash
docker compose --profile cpu up -d   # no GPU handed to the container
docker compose --profile gpu up -d   # every GPU on the host
```

The two services are otherwise identical, and share a container name, so
only one runs at a time. `gpu` needs the NVIDIA Container Toolkit on the
host; without it `up` fails outright (`could not select device driver`).

### ⚙ What compose reads from the environment

Set these in `docker/.env` or in the environment:

| Variable | Default | What it does |
| --- | --- | --- |
| `CHITRAGUPTA_WORKSPACE` | **required** | Host directory mounted at `/workspace`, where `chitragupta init` scaffolds and where drafts land |
| `CHITRAGUPTA_USER` | **required** | The unprivileged account inside the image: your own login name (`id -un`) |
| `CHITRAGUPTA_UID` / `CHITRAGUPTA_GID` | **required** | That account's numeric ids, your own (`id -u`, `id -g`). They decide who owns a file the container writes into the workspace. Avoid 1000: the Node base image has already taken it |
| `COMPOSE_PROFILES` | none | `cpu` or `gpu`; see above. Compose's own variable |
| `CHITRAGUPTA_CONTAINER_NAME` | `chitragupta-claude` | The container's name and hostname, and the agent's name in the remote-control UI |
| `CHITRAGUPTA_PROJECT_NAME` | `chitragupta` | Compose's project name, which prefixes the network. Set it per workspace, with a distinct container name, to run two of these side by side |
| `CHITRAGUPTA_IMAGE_TAG` | `latest` | Which tag to run, for example a `:tmp` build |
| `CHITRAGUPTA_CLAUDE_HOME` | `./claude` | Host directory for `/home/$CHITRAGUPTA_USER/.claude`. It persists the login, so a restart is not a re-authentication |
| `CHITRAGUPTA_CLAUDE_JSON` | none | The host's `~/.claude.json`, mounted read-only. The entrypoint copies its account record (`oauthAccount`) into the container on every start. Set it when `CHITRAGUPTA_CLAUDE_HOME` is the host's `~/.claude`. The whole file is readable by the agent, so point it at a copy holding only `oauthAccount` if yours carries secrets |
| `CHITRAGUPTA_PAPERS` | `$CHITRAGUPTA_WORKSPACE/papers` | Host directory of PDFs, mounted **read-only** at `<workspace dir>/papers`. Point it elsewhere to share one corpus across workspaces |
| `CHITRAGUPTA_WORKSPACE_DIR` | `/workspace` | Where the workspace is mounted inside the container, and where the agent runs. Give each container its own when several share one `CHITRAGUPTA_CLAUDE_HOME`: two containers on the same path take over each other's session |
| `RC_NAME` / `RC_PREFIX` | container name | The agent's name in the remote-control UI, and the prefix for sessions it spawns |
| `RC_PERMISSION_MODE` | `bypassPermissions` | Permission mode `claude remote-control` runs with. The container is the isolation boundary |
| `RC_SPAWN` | `worktree` | What a session started from the app runs in: `worktree` (its own git worktree of the workspace; `same-dir` when the workspace is not a git repository), `same-dir` or `session` |
| `RC_VENV` | none (`/opt/venv`) | A venv inside the container to run the agent from. It must use the `CHITRAGUPTA_WORKSPACE_DIR` prefix if it is in the workspace |

The three account settings have no defaults anywhere, because a wrong uid
writes files into your workspace that you cannot edit from outside the
container. They are **build** args as well, so changing one needs `docker
compose build`.

### 🛡 The supervisor: `rc-daemon.sh`

`claude remote-control` gives up after 10 minutes of persistent errors,
and that limit is hardcoded in Claude Code. The entrypoint therefore runs
the agent under `docker/rc-daemon.sh`, inside the `claude` tmux session,
which restarts it: 10 seconds after a quick exit, doubling up to 5
minutes, and 5 seconds after a run of more than 5 minutes. The entrypoint
also records the workspace trust and the Remote Control consent in the
container's `~/.claude.json`.

```bash
docker exec chitragupta-claude rc-daemon.sh status    # also the healthcheck
docker exec chitragupta-claude rc-daemon.sh restart   # retry at once, e.g. after /login
docker exec chitragupta-claude tail -f /home/$CHITRAGUPTA_USER/rc-daemon.log
```

### 🚀 First run

```bash
docker exec -it chitragupta-claude claude   # then /login
docker exec chitragupta-claude rc-daemon.sh restart   # the agent picks up the login at once
docker exec -it chitragupta-claude bash
chitragupta install os-deps                 # TeX Live, Pandoc, poppler, Vale
chitragupta init                            # scaffold /workspace
chitragupta doctor                          # what is still missing
```

The enrichment stack is a separate step, because torch would take the
image from ~2.5GB past 6GB:

```bash
chitragupta install enrich   # into /opt/venv, no sudo needed
```

### ✅ Verify the container

```bash
docker exec chitragupta-claude bash -lc '
  whoami                          # $CHITRAGUPTA_USER, uid $CHITRAGUPTA_UID
  sudo -n true && echo "sudo ok"  # what `chitragupta install os-deps` needs
  claude --version                # must work as this account, not just root
  chitragupta --version
  tmux ls                         # the "claude" session, with the agent in it
'
```

### 🔍 When the agent is not there

`docker ps` can say `Up` with no agent running, so read `docker logs
<name>` first. The common cause is a mounted `.claude` with no login:

```text
entrypoint: agent supervised as 'chitragupta-claude'
entrypoint: last output from the agent:
entrypoint:   Error: You must be logged in to use Remote Control.
entrypoint:   claude remote-control exited with code 1 after 0s
entrypoint:   restarting in 10s
```

The supervisor keeps retrying, so once you `/login` the agent comes up
on its own within 5 minutes; `rc-daemon.sh restart` skips the wait. The
healthcheck reports `unhealthy` only if the supervisor itself is gone,
not for a missing login.

Two other lines you may find there:

- `Error: Unable to determine your organization for Remote Control
  eligibility.` The login is there but the account record is not, because
  `CHITRAGUPTA_CLAUDE_HOME` is the host's `~/.claude` and the record
  lives in `~/.claude.json` beside it. Set `CHITRAGUPTA_CLAUDE_JSON` and
  recreate the container.
- `RC_SPAWN=worktree needs git in /workspace, using same-dir; git said:
  ...`. Sessions from the app then share `/workspace`. If git's message is
  `detected dubious ownership`, the workspace's owner is not
  `CHITRAGUPTA_UID`; fix the ownership, or add `git config --global --add
  safe.directory /workspace` inside the container.

Attach to the live session with:

```bash
docker exec -it chitragupta-claude tmux attach -t claude
```

## ⌨ Running pipeline commands inside the container

The commands of the README's Quickstart work directly in either
container, since `/opt/venv` is already on `PATH`:

```bash
python -m chitragupta.corpus sync
python -m chitragupta.enrich --stages embed,bertopic
python -m chitragupta.draft gate content/drafts/<slug>.md
```
