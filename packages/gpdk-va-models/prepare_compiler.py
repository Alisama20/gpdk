"""Install the checksum-pinned portable compiler without a source toolchain."""

import argparse
import hashlib
import json
import shutil
import stat
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent


def unpack(archive, output, stem):
    """Extract one compiler tree, preserving modes and rejecting unsafe paths."""
    with zipfile.ZipFile(archive) as source:
        seen = set()
        for member in source.infolist():
            path = PurePosixPath(member.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in member.filename
                or ":" in member.filename
                or not path.parts
                or path.parts[0] != stem
                or stat.S_ISLNK(member.external_attr >> 16)
                or path in seen
            ):
                raise ValueError(f"unsafe compiler archive member: {member.filename}")
            seen.add(path)
            destination = output.joinpath(*path.parts[1:])
            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with source.open(member) as reader, destination.open("wb") as writer:
                    shutil.copyfileobj(reader, writer)
                destination.chmod((member.external_attr >> 16) & 0o777 or 0o644)


def prepare(output, pin, target, archive=None):
    """Verify a pinned release bundle before installing its native compiler."""
    output = Path(output).resolve()
    if output.exists():
        raise ValueError(f"compiler output already exists: {output}")
    artifact = pin["artifacts"][target]
    stem = f"openvaf-r-osdi05-{target}-{pin['commit']}"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="compiler-", dir=output.parent
    ) as temporary:
        work = Path(temporary)
        if archive is None:
            archive = work / "bundle.zip"
            request = urllib.request.Request(
                artifact["url"], headers={"User-Agent": "gpdk-va-models"}
            )
            with (
                urllib.request.urlopen(request, timeout=60) as reader,
                archive.open("wb") as writer,
            ):
                shutil.copyfileobj(reader, writer)
        archive = Path(archive)
        with archive.open("rb") as reader:
            digest = hashlib.file_digest(reader, "sha256").hexdigest()
        if digest != artifact["sha256"]:
            raise ValueError("compiler bundle checksum mismatch")
        inner = work / "compiler.zip"
        with zipfile.ZipFile(archive) as bundle, bundle.open(f"{stem}.zip") as reader:
            with inner.open("wb") as writer:
                shutil.copyfileobj(reader, writer)
        stage = work / "compiler"
        unpack(inner, stage, stem)
        provenance = json.loads((stage / "provenance.json").read_text())
        expected = {
            "repository": pin["repository"].removesuffix(".git"),
            "commit": pin["commit"],
            "target": target,
            "osdi": "0.5",
            "portable": True,
            "cargo_lock_sha256": pin["cargo_lock_sha256"],
            "pixi_lock_sha256": pin["pixi_lock_sha256"],
        }
        if any(provenance.get(key) != value for key, value in expected.items()):
            raise ValueError("compiler provenance mismatch")
        executable = (
            stage
            / "bin"
            / ("openvaf-r.exe" if target.endswith("windows") else "openvaf-r")
        )
        if not executable.is_file() or executable.stat().st_size == 0:
            raise ValueError("compiler executable is missing or empty")
        stage.rename(output)
    return output


def main():
    """Fetch one explicitly selected, pinned platform compiler."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--target", required=True)
    parser.add_argument(
        "--archive", type=Path, help="use a local copy of the pinned bundle"
    )
    args = parser.parse_args()
    pin = json.loads((ROOT / "compiler.json").read_text())
    print(prepare(args.output, pin, args.target, args.archive))


if __name__ == "__main__":
    main()
