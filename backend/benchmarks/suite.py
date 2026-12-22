"""Run an isolated application copy. No development accounts or vectors are copied."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run():
    repo = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "backend"
        for name in ("app", "tests", "benchmarks"):
            shutil.copytree(repo / "backend" / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(repo / "data", work.parent / "data", ignore=shutil.ignore_patterns("private_issues"))
        env = {k:v for k,v in os.environ.items() if not k.startswith("SMTP_") and not k.endswith("_API_KEY")}
        env.update(ANONYMIZED_TELEMETRY="False", OMP_NUM_THREADS="3")
        return subprocess.call([sys.executable, "-m", "pytest", "tests", "-q", "--tb=short"], cwd=work, env=env)


if __name__ == "__main__":
    sys.exit(run())
