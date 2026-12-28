"""Keep the shared action's historical exceptions specific to one finding."""
from pathlib import Path
import runpy

scan = runpy.run_path(str(Path(__file__).resolve().parents[1] / "security/scan.py"))
reviewed = scan["reviewed_fixture"]
repo = "example/project"
location = {"commit": "a" * 40, "file": "fixture.ts", "line": 42}
finding = {"DetectorName": "Postgres", "Raw": "synthetic", "Verified": False}
# Independent fixture, with no private repository content.
fingerprints = {"12e6d99ffb7d851cd31519f37786726fb919f638868e88dad67488d92c50f9d5"}
assert reviewed(repo, location, finding, fingerprints)
assert not reviewed(repo + "-fork", location, finding, fingerprints)
for change in [{"commit": "a" * 39 + "b"}, {"file": "copy.ts"}, {"line": 43}]:
    assert not reviewed(repo, location | change, finding, fingerprints)
for change in [{"DetectorName": "Other"}, {"Raw": "different"}, {"Verified": True}]:
    assert not reviewed(repo, location, finding | change, fingerprints)
assert not reviewed(repo, location, finding, scan["REVIEWED_FIXTURES"])
