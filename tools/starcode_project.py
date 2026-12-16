"""ShadowBuster project commands. Delegate all authority to the installed CLI."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = Path(os.environ.get("STARCODE_HOME", Path.home() / ".codex/skills/starcode"))
CLI = [SKILL / "runtime/node.exe", SKILL / "dist/cli.js"]
ROOT_DOCS = ("PROJECT.md", "PROGRESS.md", "README.md")


def project_map():
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    docs = []
    for name in sorted(files, key=lambda p: (p not in ROOT_DOCS, p)):
        if name.startswith(("packaging/stage/", "packaging/out/", "dist/", "build/",
                            ".agents/", ".claude/", ".starcode/", "dev_runtime/", "runtime/")):
            continue
        path = ROOT / name
        if path.suffix.lower() not in {".md", ".txt", ".rst", ".adoc", ".mdx"} or path.is_symlink():
            continue
        content = path.read_bytes()
        docs.append(dict(path=name, role="entry" if name in ROOT_DOCS else "reference",
                         bytes=len(content), sha256=hashlib.sha256(content).hexdigest()))
    return {"source": "git ls-files", "truncated": False, "documents": docs,
            "profile": {"projectKind": "desktop", "languages": ["Python", "JavaScript", "HTML", "CSS"],
                        "frameworks": ["PySide6", "QtWebEngine", "QWebChannel"],
                        "entrypoints": ["main.py", "processing_cli.py", "ui/index.html"],
                        "uiAssets": "ui/", "validation": ["python -m pytest", "starcode.cmd probe-ui"]}}


def read_cli(*args):
    return json.loads(subprocess.check_output([*CLI, *args, "--json"], cwd=ROOT))


def check_delivery(meta, delivery, head):
    policy = meta["governance"]
    if not (meta["workflowMode"] == "star" and meta["status"] == "completed"
            and policy["policyVersions"]["planning"] == 3
            and policy["planDecision"] == "governed_execution"
            and policy["reviewStatus"] == policy["verificationStatus"] == "passed"
            and delivery["head"] == head and delivery["finalization"]["status"] == "ready"
            and (delivery["verification"].get("deliveryProof") or {}).get("head") == head
            and delivery["reviewBoundary"]["reviewerActorId"] != meta["ownerActorId"]):
        raise SystemExit("Blocked: expected completed policy 3 delivery with current independent proof")


def gate(task):
    meta = read_cli("workflow", "show", task)["metadata"]
    delivery = read_cli("workflow", "delivery", task, "inspect")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    check_delivery(meta, delivery, head)
    print(f"{task}@{head}")


def probe_ui():
    # Observe finite entry animations without changing app styles, event handlers or timings.
    work = ROOT / ".starcode/local/evidence/settings"
    work.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "app.js", "style.css", "draft_audio.js", "shadowbuster.svg"):
        shutil.copyfile(ROOT / "ui" / name, work / name)
    with (work / "index.html").open("a", encoding="utf8") as page:
        page.write("""
<script>
async function settled(element, flag) {
  await new Promise(requestAnimationFrame);
  const finite = element.getAnimations({subtree: true})
    .filter(a => a.effect.getComputedTiming().endTime < Infinity);
  await Promise.allSettled(finite.map(a => a.finished));
  element.dataset[flag] = "true";
}
settled(document.body, "entered");
const dialog = document.querySelector("#settings-modal");
new MutationObserver(() => {
  if (dialog.classList.contains("open")) settled(dialog, "opened");
}).observe(dialog, {attributes:true, attributeFilter:["class"]});
</script>""")
    manifest = work / "settings.json"
    shutil.copyfile(ROOT / "tests/kfl/settings.json", manifest)
    return read_cli("probe-kfl", "--manifest", manifest.relative_to(ROOT).as_posix())


def main(args):
    if args == ["project-map"]:
        print(json.dumps(project_map(), ensure_ascii=False, indent=2))
    elif args == ["probe-ui"]:
        print(json.dumps(probe_ui(), indent=2))
    elif len(args) == 2 and args[0] == "gate":
        gate(args[1])
    else:
        return subprocess.call([*CLI, *args], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
