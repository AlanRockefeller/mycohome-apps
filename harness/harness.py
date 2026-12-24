"""Runs inside every app container. Standard library only.

It loads the app, says it is ready, waits for one job on the socket, runs it and leaves. An app is
a module named app with a function run(job). To fail with a clear message, raise JobError.
"""

import json
import os
import socket
import subprocess
import sys
import threading
import traceback
from pathlib import Path


class JobError(Exception):
    """A problem with this job, explained in words for the researcher."""


class Job:
    inputs = Path("/job/in")
    work = Path("/job/work")
    outputs = Path("/job/out")

    def __init__(self, params, cpus, send):
        self.params = params
        self.cpus = cpus
        self._send = send

    def progress(self, fraction=None, note=""):
        self._send({"type": "progress", "fraction": fraction, "note": note[:500]})

    def call(self, *command, output=None, watch=None):
        """Run a program, given as separate arguments and never through a shell.

        What it prints goes to the file output, or else to the log. With watch, each line is also
        given to that function, for reporting progress.
        """
        command = [str(part) for part in command]
        if watch:
            process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                text=True, errors="replace",
            )  # fmt: skip
            for line in process.stdout:
                sys.stdout.write(line)
                watch(line)
            code = process.wait()
        else:
            with Path(output or os.devnull).open("wb") as target:
                code = subprocess.run(
                    command, stdin=subprocess.DEVNULL, stdout=target if output else None
                ).returncode
        if code != 0:
            raise JobError(f"{Path(command[0]).name} failed with exit code {code}")


def memory_trouble():
    """What the kernel says about our memory limit: words to put before an error, or nothing."""
    group = Path("/sys/fs/cgroup")
    try:
        if (group / "memory.events").exists():
            events = (group / "memory.events").read_text().split()
            killed = int(events[events.index("oom_kill") + 1]) > 0
            return "ran out of memory" if killed else ""
        # Older kernels count only how often the limit was reached, which may have been harmless.
        reached = int((group / "memory/memory.failcnt").read_text()) > 0
        return "may have run out of memory" if reached else ""
    except (OSError, ValueError, IndexError):
        return ""


def main():
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.connect("/job/ctl/sock")
    reader = connection.makefile("rb")

    def send(message):
        connection.sendall(json.dumps(message).encode() + b"\n")

    sys.modules["harness"] = sys.modules["__main__"]  # so that apps can import JobError
    import app  # before saying ready, so that a slow import delays nobody

    send({"type": "ready"})
    line = reader.readline()
    if not line:
        return
    received = json.loads(line)

    def leave_with_the_agent():
        reader.read()  # returns only when the agent has gone; then everything here must stop
        os._exit(1)

    threading.Thread(target=leave_with_the_agent, daemon=True).start()
    send({"type": "started"})
    error = None
    try:
        app.run(Job(received["params"], received["cpus"], send))
    except JobError as problem:
        error = str(problem)
    except Exception as problem:
        traceback.print_exc()
        error = f"{type(problem).__name__}: {problem}"
    if error is not None and (trouble := memory_trouble()):
        error = f"{trouble} ({error})"
    sys.stdout.flush()
    send({"type": "done", "error": error if error is None else error[:500]})


main()
