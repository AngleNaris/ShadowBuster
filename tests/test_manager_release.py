import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

import shadow_probe
from studio_backend import APP_VERSION

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("manager_package", ROOT / "packaging/make_manager_package.py")
package = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(package)


def test_probe_version_and_missing_runtime(tmp_path, monkeypatch, capsys):
    report = tmp_path / "probe.json"
    monkeypatch.setenv("SHADOW_PROBE_REPORT_FILE", str(report))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "ShadowBuster.exe"))
    assert shadow_probe.main(["--shadow-version", "--json"]) == 0
    version = json.loads(capsys.readouterr().out)
    assert json.loads(report.read_text()) == version
    assert (version["schemaVersion"], version["productId"], version["version"]) == (1, "shadowbuster", APP_VERSION)
    report.unlink()
    assert shadow_probe.main(["--shadow-self-test", "--json"]) == 1
    failed = json.loads(report.read_text())
    assert not failed["ok"]
    assert "python-runtime" in {c["id"] for c in failed["checks"] if not c["ok"]}


def test_manager_version_via_app_entry(tmp_path):
    """Manager starts the real entry point before Qt or the instance lock."""
    report = tmp_path / "version.json"
    run = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "--shadow-version", "--json"],
        cwd=tmp_path, env={**os.environ, "SHADOW_PROBE_REPORT_FILE": str(report)},
        capture_output=True, text=True, timeout=15, check=True,
    )
    assert json.loads(run.stdout) == json.loads(report.read_text()) == {
        "schemaVersion": 1, "productId": "shadowbuster", "version": APP_VERSION,
        "ok": True, "checks": [{"id": "version", "ok": True}],
    }


def test_report_does_not_overwrite(tmp_path, monkeypatch):
    report = tmp_path / "existing.json"
    report.write_text("original")
    monkeypatch.setenv("SHADOW_PROBE_REPORT_FILE", str(report))
    with pytest.raises(FileExistsError):
        shadow_probe.emit({})
    assert report.read_text() == "original"


def test_manager_archive_and_parts(tmp_path):
    for rel in ("dist/ShadowBuster/ShadowBuster.exe", "packaging/stage/runtime/env/python.exe",
                "packaging/stage/runtime/critical-manifest.sha256",
                "packaging/third-party/mastering/README.md", "packaging/stage/runtime/ignore.pyc"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(rel.encode())
    archive = tmp_path / "app.zip"
    total = package.make_archive(tmp_path, archive, APP_VERSION, "a" * 40, "2026-12-12T00:00:00Z")
    with zipfile.ZipFile(archive) as z:
        assert total == sum(i.file_size for i in z.infolist())
        manifest = json.loads(z.read("package-manifest.json"))
        assert manifest["productVersion"] == manifest["packageVersion"] == APP_VERSION
        assert len(manifest["files"]) == 4
        assert "payload/app/ShadowBuster.exe" in z.namelist()
        assert "payload/" + manifest["licensePath"] in z.namelist()
        for entry in manifest["files"]:
            data = z.read("payload/" + entry["path"])
            assert entry["size"] == len(data)
            assert entry["sha256"] == hashlib.sha256(data).hexdigest()
    parts = package.split_archive(archive, tmp_path, 500)
    assert parts[0]["filename"] == f"app.zip.part1of{len(parts)}"
    assert b"".join((tmp_path / p["filename"]).read_bytes() for p in parts) == archive.read_bytes()
    single = tmp_path / "single"
    single.mkdir()
    assert package.split_archive(archive, single) == [
        {"filename": archive.name, "sha256": package.sha256(archive), "size": archive.stat().st_size}]
