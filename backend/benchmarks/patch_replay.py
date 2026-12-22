"""Replay pinned upstream regression tests. Use a disposable offline sandbox."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

REPO = "https://github.com/more-itertools/more-itertools"
TESTS = {
    "f51a53bfd2fe9504063a33ef5f4a73e30d82d0e2": "InterleaveEvenlyTests.test_no_iterables",
    "67fcf640477c78605580f5ee703a54c73c1e7a8a": "BucketTests.test_falsey_validator_is_honoured",
    "2b8d5cddce4ea01f88a973551cd50479cf5fa45f": "BucketTests.test_in_does_not_add_key",
    "fbd55137fe47b44f55190c3714c75f1b21bf834d": "ChunkedEvenTests.test_zero_chunk_size",
}
RUN = """
import sys, unittest
sys.path.insert(0, '.')
suite = unittest.defaultTestLoader.loadTestsFromName('test_more.' + sys.argv[1])
result = unittest.TextTestRunner().run(suite)
assert result.testsRun == 1 and not result.skipped
if not result.wasSuccessful():
    failure = (result.failures + result.errors)[0]
    assert failure[0].id() == 'test_more.' + sys.argv[1]
    print('AssertionError' if result.failures else failure[1].strip().splitlines()[-1].split(':')[0])
else:
    print('PASS')
"""


def replay(repo):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", repo, *args])

    rows = []
    for commit, test in TESTS.items():
        parent = git("rev-parse", commit + "^").decode().strip()
        outcomes = []
        for revision in (parent, commit):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "more_itertools").mkdir()
                for module in ("__init__", "more", "recipes"):
                    path = f"more_itertools/{module}.py"
                    (root / path).write_bytes(git("show", f"{revision}:{path}"))
                (root / "test_more.py").write_bytes(git("show", commit + ":tests/test_more.py"))
                run = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", RUN, test],
                                     cwd=root, text=True, capture_output=True, timeout=15)
                if run.returncode:
                    raise RuntimeError(run.stderr)
                outcomes.append(run.stdout.strip())
        print(test, outcomes)
        if outcomes[0] not in {"AssertionError", "IndexError", "ValueError"} or outcomes[1] != "PASS":
            raise ValueError(outcomes)
        rows.append(dict(patch=REPO + "/commit/" + commit, parent=parent, test=test,
                         before=outcomes[0], after=outcomes[1]))
    Path(__file__).with_name("patches.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    replay(sys.argv[1])
