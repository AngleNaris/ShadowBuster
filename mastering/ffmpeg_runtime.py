"""FFmpeg selection shared by the desktop shell, audio runtime and Windows build."""
from functools import lru_cache
import os
from pathlib import Path
import subprocess


@lru_cache(maxsize=32)
def _supports_astats(executable, mtime_ns):
    # Probe the option used by written_true_peak, including for snapshot builds.
    result = subprocess.run([executable, "-hide_banner", "-h", "filter=astats"],
                            capture_output=True, timeout=5,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return result.returncode == 0 and b"measure_overall" in result.stdout


def resolve_ffmpeg(*bundled):
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    shared = os.environ.get("SHADOW_RUNTIME_FFMPEG")
    candidates = [shared if shared and Path(shared).is_absolute() else None,
                  *bundled, os.environ.get("SB_FFMPEG")]
    candidates.extend(Path(d.strip('"')) / name for d in os.get_exec_path() if d)
    checked = set()
    for candidate in candidates:
        if not candidate:
            continue
        try:
            path = Path(candidate)
            if not path.is_file():
                continue
            path = path.resolve()
            if path in checked:
                continue
            checked.add(path)
            if _supports_astats(str(path), path.stat().st_mtime_ns):
                return str(path)
        except (OSError, subprocess.TimeoutExpired):
            continue
    tried = ", ".join(sorted(map(str, checked))) or "未找到可执行文件"
    raise RuntimeError(f"找不到支持 astats measure_overall 的 FFmpeg，请设置 SB_FFMPEG。已检查 {tried}")


if __name__ == "__main__":
    print(resolve_ffmpeg())
