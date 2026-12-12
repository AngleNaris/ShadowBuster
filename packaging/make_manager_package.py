"""Build the Windows portable app and its Shadow Manager v1 release contract."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LICENSE = "app/licenses/mastering/README.md"
PART_BYTES = 512 * 1024 * 1024


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def payload(build):
    for source, dest in (
        (build / "dist/ShadowBuster", "app"),
        (build / "packaging/stage/runtime", "app/runtime"),
        (build / "packaging/third-party/mastering", "app/licenses/mastering"),
    ):
        for path in sorted(source.rglob("*")):
            if path.is_symlink() or path.is_junction():
                raise ValueError(f"Unexpected link: {path}")
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if path.suffix in {".pyc", ".pyo", ".nbc", ".nbi"}:
                continue
            yield path, f"{dest}/{path.relative_to(source).as_posix()}"


def make_archive(build, archive, version, commit, built_at):
    files = []
    names = set()
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for source, name in payload(build):
            if name.casefold() in names:
                raise ValueError(f"Duplicate Windows path: {name}")
            names.add(name.casefold())
            z.write(source, "payload/" + name)
            files.append({"path": name, "size": source.stat().st_size, "sha256": sha256(source)})
        for required in ("app/ShadowBuster.exe", LICENSE, "app/runtime/env/python.exe",
                         "app/runtime/critical-manifest.sha256"):
            z.getinfo("payload/" + required)
        manifest = {
            "schemaVersion": 1, "productId": "shadowbuster", "productVersion": version,
            "packageId": "app", "packageVersion": version, "buildCommit": commit,
            "builtAt": built_at, "licensePath": LICENSE, "files": files,
        }
        z.writestr("package-manifest.json", json.dumps(manifest, ensure_ascii=False))
        return sum(entry.file_size for entry in z.infolist())


def split_archive(archive, out, limit=PART_BYTES):
    count = (archive.stat().st_size + limit - 1) // limit
    parts = []
    with archive.open("rb") as src:
        for i in range(1, count + 1):
            suffix = f".part{i}of{count}" if count > 1 else ""
            part = out / (archive.name + suffix)
            with part.open("xb") as dst:
                remaining = limit
                while remaining and (block := src.read(min(remaining, 8 * 1024 * 1024))):
                    dst.write(block)
                    remaining -= len(block)
            parts.append({"filename": part.name, "size": part.stat().st_size, "sha256": sha256(part)})
    return parts


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path, help="isolated build root with dist and packaging")
    parser.add_argument("out", type=Path, help="new release asset directory")
    args = parser.parse_args()
    build, out = args.build.resolve(), args.out.resolve()
    if git("status", "--porcelain"):
        raise SystemExit("Release requires a clean checkout")
    commit = git("rev-parse", "HEAD")
    source = (ROOT / "studio_backend.py").read_text(encoding="utf-8")
    if (build / "studio_backend.py").read_text(encoding="utf-8") != source:
        raise SystemExit("Build source differs from the release checkout")
    version = re.search(r'^APP_VERSION = "([\d.]+)"', source, re.M)[1]
    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    installer = build / "packaging/out" / f"ShadowBuster-Setup-{version}.exe"
    archive = build / f"shadowbuster-{version}-windows-x64-app.zip"
    out.mkdir(parents=True)
    shutil.copyfile(installer, out / installer.name)
    unpacked = make_archive(build, archive, version, commit, built_at)
    release = {
        "schemaVersion": 1, "kind": "app", "id": "shadowbuster",
        "version": version, "tag": f"v{version}", "arch": "x64", "platform": "windows",
        "buildCommit": commit, "buildDirty": False, "builtAt": built_at,
        "packages": [{
            "packageId": "app", "label": "主程序与内置音频引擎", "packageVersion": version,
            "required": True, "unpackedSize": unpacked, "archiveFilename": archive.name,
            "archiveSha256": sha256(archive), "parts": split_archive(archive, out),
        }],
    }
    (out / "shadow-release.json").write_text(
        json.dumps(release, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sums = "".join(f"{sha256(p)}  {p.name}\n" for p in sorted(out.iterdir()))
    (out / "SHA256SUMS.txt").write_text(sums, encoding="ascii")
    print(sums)


if __name__ == "__main__":
    main()
