from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as workspace:
    for source in [root / "trail.calx", root / "evidence.calx", root / "tests" / "paths.calx"]:
        shutil.copyfile(source, Path(workspace) / source.name)
        subprocess.run([sys.argv[1], "fmt", "--check", source.name], cwd=workspace, check=True)
    subprocess.run([sys.argv[1], "run", "paths.calx"], cwd=workspace, check=True)
