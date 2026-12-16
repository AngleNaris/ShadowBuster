"""Project policy and portable delivery gate regression tests."""
import json

import pytest

from tools.starcode_project import ROOT, check_delivery, project_map


def test_dual_adapters_and_policy():
    adapters = json.loads((ROOT / ".starcode/schema.json").read_text())["managedAdapters"]
    for platform, entry, directory in (("codex", "AGENTS.md", ".agents"),
                                       ("claude-code", "CLAUDE.md", ".claude")):
        assert platform in adapters
        policy = (ROOT / entry).read_text(encoding="utf8")
        assert "取消 Solo 豁免" in policy and "starcode.cmd" in policy
        for name in ("star", "starba", "starteam", "starps", "starsolo"):
            skill = ROOT / directory / "skills" / name / "SKILL.md"
            assert f"name: {name}\n" in skill.read_text(encoding="utf8")


def test_project_map():
    result = project_map()
    docs = {doc["path"] for doc in result["documents"]}
    assert {"PROJECT.md", "PROGRESS.md", "README.md", "docs/WORKSPACE.md"} <= docs
    assert not any(p.startswith(("packaging/stage/", "dist/", "build/", ".pytest_cache/")) for p in docs)
    assert not result["truncated"]
    assert result["profile"]["projectKind"] == "desktop"
    for entry in result["profile"]["entrypoints"]:
        assert (ROOT / entry).is_file()
    assert "from PySide6.QtWebEngineWidgets import QWebEngineView" in (ROOT / "main.py").read_text(encoding="utf8")


def test_gate_requires_current_independent_delivery():
    head = "1" * 40
    meta = dict(workflowMode="star", status="completed", ownerActorId="author",
                governance=dict(policyVersions=dict(planning=3), planDecision="governed_execution",
                                reviewStatus="passed", verificationStatus="passed"))
    result = dict(head=head, finalization=dict(status="ready"),
                  verification=dict(deliveryProof=dict(head=head)), reviewBoundary=dict(reviewerActorId="peer"))
    check_delivery(meta, result, head)
    for change in (dict(head="2" * 40), dict(finalization=dict(status="incomplete")),
                   dict(verification={}), dict(verification=dict(deliveryProof=dict(head="2" * 40))),
                   dict(reviewBoundary=dict(reviewerActorId="author"))):
        with pytest.raises(SystemExit):
            check_delivery(meta, result | change, head)
    with pytest.raises(SystemExit):
        check_delivery(meta | dict(status="in_progress"), result, head)


def test_ci_requires_exact_candidate():
    workflow = (ROOT / ".github/workflows/starcode.yml").read_text()
    assert "pull_request:" in workflow and "vars.STARCODE_DELIVERY" in workflow
    assert 'BASH_REMATCH[2]}" == "$CANDIDATE"' in workflow
    assert "tests/test_manager_release.py" in workflow


def test_settings_state_contract():
    manifest = json.loads((ROOT / "tests/kfl/settings.json").read_text(encoding="utf8"))
    initial, opened = manifest["components"][0]["states"]
    assert initial["kind"] == "initial" and opened["kind"] == "interaction"
    assert {"type": "click", "selector": "#btn-settings"} in opened["actions"]
    assert initial["screenshot"] != opened["screenshot"]
    app = (ROOT / "ui/app.js").read_text(encoding="utf8")
    assert 'settingsModal.classList.add("open")' in app
    assert 'api.appVersion(' in app
