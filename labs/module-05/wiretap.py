"""Lab infrastructure: record the JSON-RPC traffic between an MCP client and a stdio server.

MCP Inspector shows the traffic of the sessions *it* opens. To see what your agent sends,
put this proxy between the agent and the server: it starts the server, passes every
message through unchanged and appends each one to a JSON Lines file::

    python mcp_servers/wiretap.py --log outputs/traffic.jsonl -- python mcp_servers/github_ci_standin.py

Each line is ``{"t": seconds since start, "dir": "client->server" | "server->client", "msg": {...}}``.
The proxy never prints to stdout (that is the protocol channel); its notes go to stderr.

It records message contents, including tool results. Keep the log out of version control
when a server returns anything sensitive, and redact before you share it.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import BinaryIO


def _pump(source: BinaryIO, sink: BinaryIO, direction: str, log, lock: threading.Lock, start: float) -> None:
    """Copy newline-delimited messages from source to sink, logging each one."""
    for line in iter(source.readline, b""):
        sink.write(line)
        sink.flush()
        try:
            message = json.loads(line)
        except ValueError:
            message = {"unparsed": line.decode("utf-8", "replace").rstrip("\n")}
        with lock:
            log.write(json.dumps({"t": round(time.monotonic() - start, 3), "dir": direction, "msg": message}) + "\n")
            log.flush()
    try:
        sink.close()
    except OSError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Record MCP stdio traffic to a JSON Lines file.")
    parser.add_argument("--log", required=True, help="the JSON Lines file to append to")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- then the server command")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("give the server command after --")
    path = Path(args.log)
    path.parent.mkdir(parents=True, exist_ok=True)
    start, lock = time.monotonic(), threading.Lock()
    with path.open("a", encoding="utf-8") as log:
        server = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)  # stderr passes through
        upstream = threading.Thread(target=_pump, daemon=True,
                                    args=(sys.stdin.buffer, server.stdin, "client->server", log, lock, start))
        downstream = threading.Thread(target=_pump, daemon=True,
                                      args=(server.stdout, sys.stdout.buffer, "server->client", log, lock, start))
        upstream.start()
        downstream.start()
        upstream.join()           # the client closed its end: let the server finish and exit
        try:
            code = server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.terminate()
            code = server.wait()
        downstream.join(timeout=2)
    return code


if __name__ == "__main__":
    sys.exit(main())
