from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as workspace:
    for source in [root / "trail.calx", root / "evidence.calx", root / "tests" / "paths.calx",
                   root / "observer" / "history.calx", root / "tests" / "history_cases.calx"]:
        shutil.copyfile(source, Path(workspace) / source.name)
        subprocess.run([sys.argv[1], "fmt", "--check", source.name], cwd=workspace, check=True)
    for suite in ("paths.calx", "history_cases.calx"):
        for flags in ([], ["--release"]):
            subprocess.run([sys.argv[1], "run", *flags, suite], cwd=workspace, check=True)
