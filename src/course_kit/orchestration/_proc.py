"""Process helpers for detached workers: start, liveness (with a start token against PID reuse), tree kill.

Standard library only. On Windows, liveness uses ``OpenProcess``/``GetExitCodeProcess`` (``os.kill(pid,
0)`` would terminate the process there) and the start token is the process creation time.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"


def _win_process_info(pid: int) -> tuple[bool, int | None]:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False, None
    try:
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False, None
        created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
        token = None
        if kernel32.GetProcessTimes(
            handle, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)
        ):
            token = (created.dwHighDateTime << 32) | created.dwLowDateTime
        return code.value == 259, token  # STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def start_token(pid: int) -> int | None:
    """An identifier of the process's start (creation time), or ``None`` when unknown or not running."""
    if WINDOWS:
        return _win_process_info(pid)[1]
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def alive(pid: int | None, token: int | None = None) -> bool:
    """Whether ``pid`` runs and (when ``token`` is given and known) is the same process as recorded."""
    if not pid:
        return False
    if WINDOWS:
        running, current = _win_process_info(pid)
    else:
        try:
            os.kill(pid, 0)
            running = True
        except ProcessLookupError:
            running = False
        except PermissionError:
            running = True
        if running:
            try:  # a zombie child of this process counts as finished
                done, _ = os.waitpid(pid, os.WNOHANG)
                running = done == 0
            except ChildProcessError:
                pass
        current = start_token(pid) if running else None
    if running and token is not None and current is not None and current != token:
        return False
    return running


def kill_tree(pid: int | None, token: int | None = None) -> None:
    """Terminate ``pid`` and its descendants (only if it is still the recorded process)."""
    if not alive(pid, token):
        return
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)
    else:
        import signal

        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        import time

        deadline = time.monotonic() + 2.0  # SIGKILL is asynchronous: return once the process is gone
        while alive(pid) and time.monotonic() < deadline:
            time.sleep(0.01)


def group_flags() -> dict:
    """Popen arguments that put a child in its own process group (so it can be killed as a tree)."""
    if WINDOWS:
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def detached_flags() -> dict:
    """Popen arguments for a process that outlives its parent (and its console)."""
    if WINDOWS:
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
        return {"creationflags": flags}
    return {"start_new_session": True}
