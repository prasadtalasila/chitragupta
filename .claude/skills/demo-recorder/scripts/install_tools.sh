#!/usr/bin/env bash
# Checks for, and installs, what the demo-recorder skill's steps need
# (SKILL.md, "What you need"). Ubuntu and Debian only: it installs with
# apt.
#
#   bash install_tools.sh          check, install what is missing, check again
#   bash install_tools.sh --check  check only; exit 1 if anything is missing
#
# Installs system-wide: apt packages, and agg into /usr/local/bin, through
# sudo unless run as root; svg-term-cli with `npm install -g`, through
# sudo only when the global prefix is not writable.
#
# The check uses bash builtins and the tools it looks for, nothing else,
# so tests/test_demo_recorder_install_tools.py can run it against fakes.
set -uo pipefail

missing=()

found() { printf '%s: %s\n' "$1" "$2"; }
lacking() {
  printf '%s: missing%s\n' "$1" "${2:+, $2}"
  missing+=("$1")
}

check() {
  missing=()
  local v
  v=$(asciinema --version 2>/dev/null)
  if [[ $v == "asciinema 2."* ]]; then found asciinema "$v"; else lacking asciinema "or not 2.x${v:+ ($v)}"; fi
  for v in ffmpeg agg svg-term; do
    if command -v "$v" >/dev/null; then found "$v" "$(command -v "$v")"; else lacking "$v"; fi
  done
  if command -v node >/dev/null && command -v npm >/dev/null; then
    found node/npm "$(command -v node)"
  else
    lacking node/npm
  fi
  [[ ${#missing[@]} -eq 0 ]]
}

wants() { [[ " ${missing[*]} " == *" $1 "* ]]; }

install() {
  if ! command -v apt-get >/dev/null; then
    echo "no apt-get here: install what is missing by hand (SKILL.md, \"What you need\")" >&2
    return 1
  fi
  local sudo="" npm_sudo="" packages=() arch
  [[ $EUID -eq 0 ]] || sudo=sudo
  wants asciinema && packages+=(asciinema)
  wants ffmpeg && packages+=(ffmpeg)
  wants node/npm && packages+=(nodejs npm)
  wants agg && packages+=(curl ca-certificates)
  if [[ ${#packages[@]} -gt 0 ]]; then
    $sudo apt-get update -q || return 1
    $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q "${packages[@]}" || return 1
  fi
  if wants agg; then
    arch=$(uname -m)
    curl -fsSL -o /tmp/agg "https://github.com/asciinema/agg/releases/latest/download/agg-$arch-unknown-linux-gnu" || return 1
    $sudo install -m 755 /tmp/agg /usr/local/bin/agg || return 1
    rm -f /tmp/agg
  fi
  if wants svg-term; then
    [[ -w $(npm prefix -g) ]] || npm_sudo=$sudo
    $npm_sudo npm install -g svg-term-cli || return 1
  fi
}

if [[ ${1:-} == --check ]]; then
  check || exit 1
elif ! check; then
  echo "installing: ${missing[*]}"
  install && check || exit 1
fi
