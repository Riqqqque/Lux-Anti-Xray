"""Build Lux against the stock SDK or the paired mining visibility preview."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import shutil
import subprocess
import tempfile
import tomllib
import zipfile

PIN = "39039facc6f4dc9e79e1ac3e01abc231efdebb88"
SDK = "638e3afc178a43632ecadc7993f040ac227d4ec5"
# Several development hosts use API 1.6 with incompatible function numbers.
OBSERVER_MANIFEST = "4e61ef1ee76b37512cda89e4c03c5c2d7431541596fd43bf36efd60f547700e8"
ROOT = Path(__file__).resolve().parents[1]


def stage_stock(repo, work):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    if git("rev-parse", PIN + ":plugins/sdk").decode().strip() != SDK:
        raise SystemExit("The selected SDK does not match Calcite " + PIN)
    with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", SDK))) as sdk:
        sdk.extractall(work / "build/sdk")
    for name in ["calx.toml", "lux.calx"]:
        shutil.copyfile(ROOT / name, work / name)
    return (ROOT / "plugin.toml").read_bytes()


def stage_observer(kit, work):
    manifest = (kit / "manifest.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != OBSERVER_MANIFEST:
        raise SystemExit("Expected the mining-repairs-39039facc preview manifest")
    hashes = json.loads(manifest)["files"]
    for name in ["calcite.exe", "wasmtime.dll", "plugins/api/v1/calcite_v1.toml"]:
        with (kit / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != hashes[name]:
                raise SystemExit("Preview file mismatch: " + name)
    for name, expected in hashes.items():
        if name.startswith("plugins/sdk/"):
            target = work / "build" / name.removeprefix("plugins/")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(kit / name, target)
            with target.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                    raise SystemExit("Preview SDK mismatch: " + name)

    src = ROOT / "observer"
    metadata = (src / "plugin.toml").read_bytes()
    plugin = tomllib.loads(metadata.decode("utf-8"))
    if (plugin["id"] != "lux_antixray" or plugin["version"] != "0.3.0"
            or plugin["api_version"] != "1.6" or not {"mining_observer", "visibility_control"} <= set(plugin["capabilities"])):
        raise SystemExit("Expected Lux Anti-X-ray 0.3.0 with its two preview capabilities on API 1.6")
    project = (ROOT / "calx.toml").read_text(encoding="utf-8")
    project = project.replace('version = "0.1.0"', 'version = "0.3.0"', 1)
    config = tomllib.loads(project)
    if (config["package"]["version"] != plugin["version"]
            or config["dependencies"]["calcite"]["path"] != "build/sdk"):
        raise SystemExit("The staged project must reference the verified preview SDK")
    (work / "calx.toml").write_text(project, encoding="utf-8")
    for source in src.glob("*.calx"):
        shutil.copyfile(source, work / source.name)
    template = (src / "config.toml").read_text(encoding="utf-8")
    tomllib.loads(template)
    (work / "defaults.calx").write_text(
        "module defaults\n\npub fn template() -> String {\n    return String("
        + json.dumps(template, ensure_ascii=False) + ")\n}\n", encoding="utf-8", newline="\n")
    return metadata


def main(repo, calx, observer=False):
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as stage:
        work = Path(stage)
        metadata = stage_observer(Path(repo), work) if observer else stage_stock(repo, work)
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
            server = Path(repo).resolve() / "calcite.exe"
            bundle = work / "lux_antixray"
            bundle.mkdir()
            for name, data in files.items():
                (bundle / name).write_bytes(data)
            subprocess.run([server, "--pack-plugin", bundle.name], cwd=work, check=True)
            archive = work / "lux_antixray.calcite"
            with zipfile.ZipFile(archive) as packed:
                if sorted(packed.namelist()) != sorted(files) or any(
                        packed.read(name) != data for name, data in files.items()):
                    raise SystemExit("Unexpected plugin archive contents")
            output = dest.with_suffix(".calcite")
            shutil.copyfile(archive, output)
            if output.read_bytes() != archive.read_bytes():
                raise SystemExit("Plugin copy mismatch")
            print("Private archive SHA256", hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observer", action="store_true", help="Use the private preview kit")
    parser.add_argument("repo", help="Calcite checkout, or preview kit with --observer")
    parser.add_argument("calx", help="Calx executable")
    main(**vars(parser.parse_args()))
