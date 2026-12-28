"""Keep scanner output local. Only print locations and rule names to Actions."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from collections import Counter

RULES = Path(__file__).with_name("rules.yml")


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def base_commit():
    base = os.environ.get("SECURITY_BASE", "")
    if not base or base == "0" * 40:
        return None
    if base != "origin/main" and not re.fullmatch("[0-9a-f]{40}", base):
        sys.exit("Invalid security scan base")
    return git("merge-base", base, "HEAD").decode().strip()


def run(command, cwd=".", allowed=(0,)):
    # Some detectors print the complete credential even in JSON mode.
    result = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if result.returncode not in allowed:
        raise RuntimeError(f"scanner exited {result.returncode}")
    return result.stdout


def gitleaks(base):
    commits = f"{base}..HEAD" if base else "HEAD"
    report = run(["gitleaks", "git", "--redact", "--no-banner", "--exit-code=10",
                  "--report-format=json", "--report-path=-", "--log-opts", commits], allowed=(0, 10))
    for item in json.loads(report):
        yield item["RuleID"], item["File"], item["StartLine"], item["Commit"][:12]


# Reviewed historical false positives (four synthetic Postgres URLs and one
# Box detector false positive). Keep private paths and values out of this
# public action. A copy in any other commit must still fail the scan.
REVIEWED_FIXTURES = frozenset({
    "aaa004dc3c95f981c5b50f9ceeff80fb55f137362ba09d03f491a87466fb8825",
    "ca00b289fb38f806a1b897b601fad3ef88d87d7b588100b4bdcb7510e2c8a3b6",
    "af703bfc844a9840c34796153b36400ad1dc7bda52781988684c4c9b36653974",
    "1aacc51c170ed45de8fea7abc17eab74d4dd36efe430060e25390e2d69c6312e",
    "feb275b522feff6b118e5eac8a4547b1d207dd24acb47e51edca22f4e0896d5f",
})


def reviewed_fixture(repository, loc, item, fingerprints):
    if item.get("Verified") is not False or item["DetectorName"] not in ("Postgres", "Box"):
        return False
    fields = [repository, loc["commit"], loc["file"], loc["line"], item["DetectorName"], item.get("Raw")]
    key = json.dumps(fields, separators=(",", ":")).encode()
    return hashlib.sha256(key).hexdigest() in fingerprints


def trufflehog(base):
    command = ["trufflehog", "git", Path.cwd().as_uri(), "--branch=HEAD",
               "--no-update", "--no-verification", "--fail-on-scan-errors", "--json"]
    if base:
        command.append(f"--since-commit={base}")
    for line in run(command).splitlines():
        item = json.loads(line)
        loc = item["SourceMetadata"]["Data"]["Git"]
        if reviewed_fixture(os.environ.get("GITHUB_REPOSITORY"), loc, item, REVIEWED_FIXTURES):
            print("TruffleHog: matched a reviewed historical test fixture")
            continue
        yield item["DetectorName"], loc["file"], loc["line"], loc["commit"][:12]


def opengrep(base):
    command = ["opengrep", "scan", "--config", str(RULES), "--json"]
    if base:
        command.append(f"--baseline-commit={base}")
    report = json.loads(run([*command, "."]))
    for item in report["results"]:
        yield item["check_id"], item["path"], item["start"]["line"]
    if report["errors"]:
        print(f"Opengrep: {len(report['errors'])} diagnostics. Check scan coverage locally.")


def workflows(root):
    report = run(["zizmor", "--offline", "--no-config", "--no-exit-codes",
                  "--min-severity=high", "--min-confidence=high", "--format=json", "."], root)
    for item in json.loads(report):
        loc = item["locations"][0]
        symbolic = loc["symbolic"]
        key = (item["ident"], symbolic["key"]["Local"]["verbatim_path"],
               json.dumps(symbolic["route"], sort_keys=True))
        yield key, loc["concrete"]["location"]["start_point"]["row"] + 1


def zizmor(base):
    previous = Counter()
    if base:
        with tempfile.TemporaryDirectory() as root:
            # Materialize only workflow and action blobs, never symlinks or Git hooks.
            for path in git("ls-tree", "-rz", "--name-only", base).decode().split("\0"):
                if path.startswith(".github/workflows/") or Path(path).name in ("action.yml", "action.yaml"):
                    dest = Path(root, path)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(git("show", f"{base}:{path}"))
            if any(Path(root).iterdir()):
                previous.update(key for key, _ in workflows(root))
    for key, line in workflows("."):
        if previous[key]:
            previous[key] -= 1
        else:
            yield key[0], key[1], line


def main():
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        sys.exit("Security scans require fetch-depth 0")
    base = base_commit()
    failed = False
    for name, scan in [("Gitleaks", gitleaks), ("TruffleHog", trufflehog),
                       ("Opengrep", opengrep), ("zizmor", zizmor)]:
        try:
            count = 0
            for count, finding in enumerate(scan(base), 1):
                if count <= 50:
                    print(f"{name}: finding {json.dumps(finding)}")
            print(f"{name}: {count} findings")
            failed |= count > 0
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
            print(f"{name}: scan failed ({type(error).__name__}). Run the scanner locally.")
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
