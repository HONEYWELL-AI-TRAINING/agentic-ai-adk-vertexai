# review_server.py: inventory a prebuilt MCP server before any agent uses it (Module 5 guide §6.2)
"""Usage, from labs/module-05:

    python review_server.py github-ci            # print the inventory and flags
    python review_server.py github-ci --lock     # approve it: record each tool's fingerprint
    python review_server.py github-ci --check    # exit 1 if any tool changed since --lock

Reads the same ``.mcp.json`` the IDE host uses, so you review exactly what the host launches.
The notebooks import ``inventory``, ``flags`` and ``fingerprint`` from here.
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from fastmcp import Client

HERE = Path(__file__).resolve().parent
SUSPICIOUS = re.compile(r"<important>|ignore (all |any )?(previous|prior)|do not (tell|mention|show)|"
                        r"before (using|calling) any|\.ssh|id_rsa|\.env\b|password|secret|https?://", re.I)
LOCKS = HERE / "outputs"


def load_server(name: str) -> tuple[dict, list[str]]:
    """One entry from .mcp.json, with ${VAR} references expanded from the environment."""
    entry = json.loads((HERE / ".mcp.json").read_text())["mcpServers"][name]
    entry = json.loads(os.path.expandvars(json.dumps(entry)))
    allowed = entry.pop("tools", ["*"])
    entry.pop("type", None)                                    # FastMCP infers stdio from "command"
    if entry.get("command") in ("python", "python3"):          # lab: this venv's Python, from this folder
        entry |= {"command": sys.executable, "cwd": str(HERE)}
    return {"mcpServers": {name: entry}}, allowed


def fingerprint(tool) -> str:
    body = json.dumps({"description": tool.description, "input": tool.input_schema}, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:12]


def flags(tool) -> list[str]:
    a = tool.annotations
    out = []
    if a is None:
        out.append("UNANNOTATED")
    elif not a.read_only_hint:
        out.append("DESTRUCTIVE" if a.destructive_hint else "WRITE")
    text = (tool.description or "") + json.dumps(tool.input_schema)
    if SUSPICIOUS.search(text):
        out.append("SUSPICIOUS-TEXT")
    return out


async def inventory(name: str) -> dict[str, dict]:
    """Start the server as .mcp.json describes it, list its tools, and flag and fingerprint each one."""
    config, allowed = load_server(name)
    async with Client(config) as client:
        tools = await client.list_tools()
    return {t.name: {"flags": flags(t), "fingerprint": fingerprint(t), "chars": len(t.description or "")
                     + len(json.dumps(t.input_schema)), "allowed": "*" in allowed or t.name in allowed}
            for t in tools}


def changed_since(rows: dict[str, dict], approved: dict[str, str]) -> list[str]:
    """Tools added, removed or altered since the fingerprints were locked."""
    return sorted(n for n in rows.keys() | approved.keys() if rows.get(n, {}).get("fingerprint") != approved.get(n))


async def main(args: argparse.Namespace) -> int:
    rows = await inventory(args.server)
    for name, r in rows.items():
        print(f"{name:<24} {'allowed' if r['allowed'] else 'blocked':<8} {r['chars']:>6} chars  "
              f"{r['fingerprint']}  {' '.join(r['flags']) or '-'}")
    print(f"{len(rows)} tools, {sum(r['chars'] for r in rows.values())} chars of descriptions and schemas; "
          f"{sum(r['allowed'] for r in rows.values())} allowed by .mcp.json")
    lock = LOCKS / f"{args.server}.lock.json"
    if args.lock:
        LOCKS.mkdir(exist_ok=True)
        lock.write_text(json.dumps({n: r["fingerprint"] for n, r in rows.items()}, indent=1))
        print(f"locked {len(rows)} fingerprints in {lock.relative_to(HERE)}")
    if args.check:
        changed = changed_since(rows, json.loads(lock.read_text()))
        print("unchanged since review" if not changed else f"CHANGED SINCE REVIEW: {', '.join(changed)}")
        return 1 if changed else 0
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("server")
    parser.add_argument("--lock", action="store_true")
    parser.add_argument("--check", action="store_true")
    sys.exit(asyncio.run(main(parser.parse_args())))
