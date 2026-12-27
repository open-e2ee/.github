#!/usr/bin/env bash
set -euo pipefail
bin=$(mktemp -d "$RUNNER_TEMP/security.XXXXXXXX")
cd "$bin"

install_tool() {
  local tool=$1 path=$2 digest=$3
  curl --proto '=https' -fsSL --retry 3 --max-time 120 "https://github.com/$path" -o download
  echo "$digest  download" | sha256sum -c -
  if [[ $path == *.tar.gz ]]; then
    tar xzf download "$tool"
  else
    mv download "$tool"
  fi
  chmod +x "$tool"
}

install_tool gitleaks gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz \
  551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
install_tool trufflehog trufflesecurity/trufflehog/releases/download/v3.101.0/trufflehog_3.101.0_linux_amd64.tar.gz \
  6e23e5a51c4be627243c31300c3b00f0aa8582d8de691c6be1d0a0b4e4108b67
install_tool opengrep opengrep/opengrep/releases/download/v2.2.0/opengrep_linux_x86 \
  c5c4eaa125fb86348107e90faedee4fb8dfcd69b02eede3d035a7dd798e73a74
install_tool zizmor zizmorcore/zizmor/releases/download/v1.33.1/zizmor-x86_64-unknown-linux-gnu.tar.gz \
  3e6a301c7a820a2501915f5a9de8c0486da82bdec7965f068477538a98743d43

echo "$bin" >> "$GITHUB_PATH"
