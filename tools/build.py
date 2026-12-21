"""Build the stock observer against an immutable snapshot of the Calcite SDK."""
from pathlib import Path
import hashlib
import io
import shutil
import subprocess
import sys
import tempfile
import zipfile

PIN = "39039facc6f4dc9e79e1ac3e01abc231efdebb88"
SDK = "638e3afc178a43632ecadc7993f040ac227d4ec5"
ROOT = Path(__file__).resolve().parents[1]


def main(repo, calx):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    if git("rev-parse", PIN + ":plugins/sdk").decode().strip() != SDK:
        raise SystemExit("The selected SDK does not match Calcite " + PIN)
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as stage:
        work = Path(stage)
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", SDK))) as sdk:
            sdk.extractall(work / "build/sdk")
        for name in ["calx.toml", "lux.calx", "trail.calx"]:
            shutil.copyfile(ROOT / name, work / name)
        for args in [["fmt", "--check", "lux.calx"], ["fmt", "--check", "trail.calx"],
                     ["check", "lux.calx"],
                     ["build", "--target", "wasm32", "--safe-only", "lux.calx", "-o", "plugin.wasm"]]:
            subprocess.run([calx, *args], cwd=work, check=True)
        binary = (work / "plugin.wasm").read_bytes()
        if binary[:8] != b"\0asm\1\0\0\0":
            raise SystemExit("Invalid Wasm header")
        dest = build / "lux_antixray"
        dest.mkdir(exist_ok=True)
        (dest / "plugin.wasm").write_bytes(binary)
        shutil.copyfile(ROOT / "plugin.toml", dest / "plugin.toml")
        print("Wasm SHA256", hashlib.sha256(binary).hexdigest())


if __name__ == "__main__":
    main(*sys.argv[1:])
