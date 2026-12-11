"""Desktop-owned child process lifecycle, shared by processing and GPU validation."""
import os
import signal
import subprocess
import threading

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

# 活跃子进程注册表：窗口关闭 / 全局停止时兜底清树，防止后台残留继续跑
_ACTIVE = set()
_ACTIVE_LOCK = threading.Lock()


def kill_tree(proc):
    """终止整棵进程树。proc.kill() 只杀直接子进程，demucs 的 DataLoader
    worker 等孙进程会残留继续占用 CPU/GPU。Windows 用 taskkill /T 连根拔；
    POSIX 下管线子进程以独立进程组启动（见 _run_stream 的 start_new_session），
    killpg(pgid=pid) 一次带走整棵树。"""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True, timeout=15, creationflags=_NO_WINDOW,
            )
        except Exception:
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=5)


_closing = False


def spawn(cmd, **kwargs):
    with _ACTIVE_LOCK:
        if _closing:
            raise RuntimeError("应用正在关闭")
        proc = subprocess.Popen(cmd, creationflags=_NO_WINDOW, start_new_session=os.name != "nt", **kwargs)
        _ACTIVE.add(proc)
        return proc


def release(proc):
    try:
        if proc.poll() is None:
            kill_tree(proc)
    finally:
        with _ACTIVE_LOCK:
            _ACTIVE.discard(proc)


def capture(cmd, *, input=None, timeout=None, env=None, cwd=None):
    env = dict(os.environ if env is None else env)
    env["PYTHONIOENCODING"] = "utf-8"
    proc = spawn(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    try:
        stdout, stderr = proc.communicate(input=input, timeout=timeout)
        return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)
    finally:
        release(proc)


def terminate_all():
    """杀掉所有仍活跃的管线子进程（UI 关闭时调用）。"""
    global _closing
    with _ACTIVE_LOCK:
        _closing = True
        procs = list(_ACTIVE)
    for p in procs:
        kill_tree(p)
