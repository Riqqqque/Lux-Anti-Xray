"""Build the 0.1.0 trail recorder or the 0.3.1 observer against a pinned Calcite SDK."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import tomllib
import zipfile

# Each target is a Calcite commit and the tree of its plugins/sdk folder.
STOCK = ("39039facc6f4dc9e79e1ac3e01abc231efdebb88", "638e3afc178a43632ecadc7993f040ac227d4ec5")
OBSERVER = ("9c4f9005f0433c1ca1e29c6cb4b992e9f32a3a8c", "83f080df14abe2cd91e3d63f6778b52fa2c60303")
ROOT = Path(__file__).resolve().parents[1]


def stage_sdk(repo, work, target):
    pin, tree = target

    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    if git("rev-parse", pin + ":plugins/sdk").decode().strip() != tree:
        raise SystemExit("The selected SDK does not match Calcite " + pin)
    with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", tree))) as sdk:
        sdk.extractall(work / "build/sdk")


def stage_stock(repo, work):
    stage_sdk(repo, work, STOCK)
    for name in ["calx.toml", "lux.calx"]:
        shutil.copyfile(ROOT / name, work / name)
    return (ROOT / "plugin.toml").read_bytes()


def stage_observer(repo, work):
    stage_sdk(repo, work, OBSERVER)
    src = ROOT / "observer"
    metadata = (src / "plugin.toml").read_bytes()
    plugin = tomllib.loads(metadata.decode("utf-8"))
    if (plugin["id"] != "lux_antixray" or plugin["version"] != "0.3.1"
            or plugin["api_version"] != "1.9" or not {"mining_observer", "visibility_control"} <= set(plugin["capabilities"])):
        raise SystemExit("Expected Lux Anti-X-ray 0.3.1 with its two mining capabilities on API 1.9")
    project = (ROOT / "calx.toml").read_text(encoding="utf-8")
    project = project.replace('version = "0.1.0"', 'version = "0.3.1"', 1)
    config = tomllib.loads(project)
    if (config["package"]["version"] != plugin["version"]
            or config["dependencies"]["calcite"]["path"] != "build/sdk"):
        raise SystemExit("The staged project must reference the verified SDK")
    (work / "calx.toml").write_text(project, encoding="utf-8")
    for source in src.glob("*.calx"):
        shutil.copyfile(source, work / source.name)
    template = (src / "config.toml").read_text(encoding="utf-8")
    tomllib.loads(template)
    (work / "defaults.calx").write_text(
        "module defaults\n\npub fn template() -> String {\n    return String("
        + json.dumps(template, ensure_ascii=False) + ")\n}\n", encoding="utf-8", newline="\n")
    return metadata


def main(repo, calx, observer=None):
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as stage:
        work = Path(stage)
        metadata = stage_observer(repo, work) if observer else stage_stock(repo, work)
        for name in ["trail.calx", *(["evidence.calx"] if observer else [])]:
            shutil.copyfile(ROOT / name, work / name)
        for source in sorted(work.glob("*.calx")):
            subprocess.run([calx, "fmt", "--check", source.name], cwd=work, check=True)
        subprocess.run([calx, "check", "lux.calx"], cwd=work, check=True)
        profile = ["--release"] if observer else []
        subprocess.run([calx, "build", *profile, "--target", "wasm32", "--safe-only",
                        "lux.calx", "-o", "plugin.wasm"], cwd=work, check=True)
        binary = (work / "plugin.wasm").read_bytes()
        if binary[:8] != b"\0asm\1\0\0\0":
            raise SystemExit("Invalid Wasm header")
        dest = (build / "observer" if observer else build) / "lux_antixray"
        dest.mkdir(parents=True, exist_ok=True)
        files = {"plugin.wasm": binary, "plugin.toml": metadata}
        if any(p.name not in files or p.is_symlink() or not p.is_file() for p in dest.iterdir()):
            raise SystemExit(f"Unexpected files in {dest}. Use a clean output directory.")
        for name, data in files.items():
            (dest / name).write_bytes(data)
            if (dest / name).read_bytes() != data:
                raise SystemExit("Output verification failed: " + name)
        print("Wasm SHA256", hashlib.sha256(binary).hexdigest())
        if observer:
            server = observer.resolve() / "calcite.exe"
            # A Calcite CI build runs its test suites unless it is told to act as the server.
            env = dict(os.environ, CALCITE_CI_ROLE="server")
            bundle = work / "lux_antixray"
            bundle.mkdir()
            for name, data in files.items():
                (bundle / name).write_bytes(data)
            subprocess.run([server, "--pack-plugin", bundle.name], cwd=work, env=env, check=True)
            archive = work / "lux_antixray.calcite"
            with zipfile.ZipFile(archive) as packed:
                if sorted(packed.namelist()) != sorted(files) or any(
                        packed.read(name) != data for name, data in files.items()):
                    raise SystemExit("Unexpected plugin archive contents")
            output = dest.with_suffix(".calcite")
            shutil.copyfile(archive, output)
            if output.read_bytes() != archive.read_bytes():
                raise SystemExit("Plugin copy mismatch")
            print("Archive SHA256", hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observer", type=Path, metavar="SERVER", help="Build 0.3.1 and pack it with the server in this folder")
    parser.add_argument("repo", help="Calcite checkout that contains the pinned commit")
    parser.add_argument("calx", help="Calx executable")
    main(**vars(parser.parse_args()))
