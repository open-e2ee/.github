#!/usr/bin/env bash
# Exercise the installed binaries against a disposable, offline Git repository.
set -euo pipefail
action="$(cd "$(dirname "$0")/../security" && pwd)"
python3 -I "$action/../scripts/test-reviewed-fixtures.py"
repo=$(mktemp -d)
trap 'rm -rf "$repo"' EXIT
cd "$repo"
git init -q -b main
git config user.name fixture
git config user.email fixture@example.invalid
git config core.hooksPath /dev/null
mkdir -p .github/workflows
cat > .github/workflows/job.yml <<'YML'
name: tests
on: push
permissions: {}
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo ok
YML
echo 'const ok = true' > test.ts
git add .
git commit -qm base
SECURITY_BASE=$(git rev-parse HEAD)
export SECURITY_BASE
scan() { python3 -I "$action/scan.py"; }
scan
SECURITY_BASE="" scan
echo 'eval(request.body)' >> test.ts
# Generate a fake token at runtime. Verification must stay offline.
token="ghp_$(openssl rand -hex 18)"
printf 'const token = "%s"\n' "$token" >> test.ts
sed 's/echo ok/echo ${{ github.event.issue.title }}/' .github/workflows/job.yml > changed
mv changed .github/workflows/job.yml
echo 'import os; os.system(command)' > example.py
echo 'fn launch() { Command::new("sh").arg("-c"); }' > example.rs
echo 'no_tls_verify = true' > example.tf
git add .
if "$action/pre-commit" > hook.log 2>&1; then exit 1; fi
git commit -qm fixture
git checkout -q --detach
if scan > scan.log 2>&1; then exit 1; fi
for tool in Gitleaks TruffleHog Opengrep zizmor; do
  grep -q "^$tool: finding" scan.log || { echo "Missing $tool finding"; exit 1; }
done
for rule in dynamic-code unsafe-python-process unsafe-rust-process insecure-infrastructure; do
  grep -q "^Opengrep: finding .*$rule" scan.log || { echo "Missing $rule"; exit 1; }
done
if grep -Fq "$token" scan.log hook.log; then exit 1; fi
git restore --source="$SECURITY_BASE" --staged --worktree .
"$action/pre-commit"
git commit -qm cleanup
if scan > scan.log 2>&1; then exit 1; fi
grep -q '^Gitleaks: finding' scan.log
if SECURITY_BASE=invalid scan > scan.log 2>&1; then exit 1; fi
echo "PASS clean tree, staged changes, four detectors, redaction, removed secret and invalid base"
