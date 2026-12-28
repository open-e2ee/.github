# Security scans

Use this action in a separate job on Ubuntu 24.04 x64. Grant only
`contents: read`. Check out the repository with `fetch-depth: 0` and
`persist-credentials: false`. Pin the action to a reviewed commit.

Pass the pull request base SHA, the previous push SHA or `origin/main`
as the `base` input. The action compares the checkout with the merge base.
Omit the input for a full audit.

- Gitleaks and TruffleHog inspect commits reachable from HEAD. Both can
  flag test data. TruffleHog skips credential verification. It reports
  two reviewed historical test fixtures separately. Each fingerprint binds
  the repository, full commit, file, line, detector and exact matched value.
  Copies in new commits still fail the scan.
- Opengrep applies the local rules in `rules.yml` to source files.
- zizmor checks workflows and actions offline. It reports high severity
  findings with high confidence. The comparison uses the rule, file and
  YAML path.

A finding or a scanner failure fails the job. The log lists up to 50
locations per tool. Inspect the source locally. Revoke exposed credentials
before removing them. A CI run starts after the push.

## Check staged changes

Install the Gitleaks CLI. Check `git config --get core.hooksPath` and
`git rev-parse --git-path hooks/pre-commit` in the target clone.
If the clone has a hook, add the command from [pre-commit](pre-commit)
to that hook. Otherwise, copy the executable to the hook path.
Git shares this hook across worktrees. New clones need their own setup.

## Update a scanner

Check the release asset and SHA-256 digest in `install.sh`. Run
`bash scripts/test-security.sh` with the four binaries on PATH.
The test uses a disposable repository and synthetic data.
After review, update each caller to the new commit.
