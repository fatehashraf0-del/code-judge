"""Runs ONE program ONCE inside a fresh, locked-down, disposable Docker container.

The runner never receives expected outputs. It only returns what the program printed.
Comparing with the expected output happens outside, in the judge worker.
"""
import os
import subprocess
import threading
import time
import uuid

DOCKER = os.environ.get("DOCKER_BIN", "docker")

# Extra time allowed on top of the problem's time limit, because starting a container
# takes a moment. (A more precise CPU-time measurement can be added later.)
STARTUP_GRACE_MS = int(os.environ.get("STARTUP_GRACE_MS", "1000"))
MAX_OUTPUT_BYTES = int(os.environ.get("MAX_OUTPUT_BYTES", str(1024 * 1024)))  # 1 MB

LANGUAGES = {
    "python": {
        "image": "judge-sandbox-python",
        "run": 'printf "%s" "$CODE" > /tmp/main.py && exec python3 -I /tmp/main.py',
    },
}


def _docker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([DOCKER, *args], capture_output=True, text=True, timeout=30)


def _feed(pipe, data: bytes):
    """Send the input to the program's stdin (in a thread, so a program that never
    reads its input cannot block us)."""
    try:
        pipe.write(data)
        pipe.close()
    except Exception:
        pass


def _drain(pipe, box: dict, key: str, on_overflow):
    """Read the program's output, but never keep more than MAX_OUTPUT_BYTES."""
    chunks, total = [], 0
    while True:
        chunk = pipe.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_OUTPUT_BYTES:
            box["overflow"] = True
            on_overflow()
            break
        chunks.append(chunk)
    box[key] = b"".join(chunks)


def run_in_sandbox(language: str, code: str, stdin_text: str,
                   time_limit_ms: int, memory_limit_mb: int) -> dict:
    lang = LANGUAGES[language]
    name = f"sbx-{uuid.uuid4().hex[:16]}"
    cmd = [
        DOCKER, "run", "--name", name, "-i",
        "--network", "none",                            # no network at all
        "--read-only",                                  # read-only root filesystem
        "--tmpfs", "/tmp:rw,exec,nosuid,nodev,size=16m",  # small writable workspace
        "--memory", f"{memory_limit_mb}m",
        "--memory-swap", f"{memory_limit_mb}m",         # no swap: memory limit is real
        "--pids-limit", "64",                           # stops fork bombs
        "--cpus", "1",
        "--cap-drop", "ALL",                            # drop all Linux capabilities
        "--security-opt", "no-new-privileges",
        "--user", "10001:10001",                        # never root
        "--workdir", "/tmp",
        "-e", "CODE",                                   # the code arrives as an env variable
        lang["image"],
        "sh", "-c", lang["run"],
    ]
    env = {**os.environ, "CODE": code}
    box: dict = {"overflow": False}
    kill = lambda: _docker("kill", name)  # noqa: E731
    timed_out = False
    started = time.monotonic()

    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env=env)
        threads = [
            threading.Thread(target=_feed, args=(proc.stdin, stdin_text.encode()), daemon=True),
            threading.Thread(target=_drain, args=(proc.stdout, box, "stdout", kill), daemon=True),
            threading.Thread(target=_drain, args=(proc.stderr, box, "stderr", kill), daemon=True),
        ]
        for t in threads:
            t.start()
        try:
            proc.wait(timeout=(time_limit_ms + STARTUP_GRACE_MS) / 1000)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill()
            proc.wait(timeout=10)
        for t in threads[1:]:
            t.join(timeout=5)
        elapsed_ms = int((time.monotonic() - started) * 1000)
        exit_code = proc.returncode

        oom = False
        info = _docker("inspect", "-f", "{{.State.OOMKilled}}", name)
        if info.returncode == 0:
            oom = info.stdout.strip() == "true"
    except Exception as exc:  # the platform failed, not the student's code
        return {"status": "internal_error", "stdout": "", "stderr": str(exc),
                "exit_code": None, "time_ms": 0}
    finally:
        try:
            _docker("rm", "-f", name)  # the container is always removed
        except Exception:
            pass

    stdout = box.get("stdout", b"").decode(errors="replace")
    stderr = box.get("stderr", b"").decode(errors="replace")[:4000]

    if exit_code == 125:  # the docker command itself failed
        status = "internal_error"
    elif box["overflow"]:
        status = "output_limit"
    elif timed_out:
        status = "timeout"
    elif oom:
        status = "memory_limit"
    elif exit_code != 0:
        status = "runtime_error"
    else:
        status = "ok"
    return {"status": status, "stdout": stdout, "stderr": stderr,
            "exit_code": exit_code, "time_ms": elapsed_ms}
