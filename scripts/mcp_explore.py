"""Drives the Playwright MCP server over stdio, the way a coding agent does.

Starts the real @playwright/mcp server, opens the store, reads it, opens a product,
reads the product page, takes a screenshot, and writes the whole session (including
the Playwright code the server returns for each action) to docs/mcp-session.md.

Requires Node (the MCP server is a Node package). Run: python scripts/mcp_explore.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SERVER = ["npx", "--yes", "@playwright/mcp@0.0.87", "--headless", "--isolated"]
URL = "https://www.demoblaze.com/"

transcript: list[dict] = []
steps: list[tuple[str, str]] = []
snippets: list[str] = []


class McpSession:
    def __init__(self) -> None:
        self.process = subprocess.Popen(
            SERVER,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self.next_id = 1

    def send(self, method: str, params: dict | None = None, label: str | None = None):
        params = params or {}
        message_id = self.next_id
        self.next_id += 1
        request = {"jsonrpc": "2.0", "id": message_id, "method": method, "params": params}
        transcript.append({"direction": "request", "label": label or method, "body": request})
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()

        while True:
            assert self.process.stdout is not None
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError(f"server closed while waiting for {method}")
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if message.get("id") == message_id:
                transcript.append({"direction": "response", "label": label or method, "body": message})
                return message

    def notify(self, method: str) -> None:
        request = {"jsonrpc": "2.0", "method": method, "params": {}}
        transcript.append({"direction": "request", "label": method, "body": request})
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()

    def call(self, name: str, arguments: dict | None = None, label: str | None = None):
        return self.send("tools/call", {"name": name, "arguments": arguments or {}}, label or name)

    def close(self) -> None:
        self.process.kill()


def text_of(response: dict) -> str:
    content = (response.get("result") or {}).get("content") or []
    return "\n".join(part.get("text", "") for part in content if part.get("type") == "text")


def main() -> int:
    session = McpSession()
    try:
        init = session.send(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "ziad-explorer", "version": "1.0.0"},
            },
        )
        server = (init.get("result") or {}).get("serverInfo") or {}
        steps.append(("initialize", f"server {server.get('name')} {server.get('version')}"))
        session.notify("notifications/initialized")

        tools = session.send("tools/list")
        names = [tool["name"] for tool in (tools.get("result") or {}).get("tools", [])]
        steps.append(("tools/list", f"{len(names)} tools: {', '.join(names)}"))

        session.call("browser_navigate", {"url": URL})
        steps.append(("browser_navigate", f"opened {URL}"))

        first = text_of(session.call("browser_snapshot"))
        steps.append(("browser_snapshot", f"{len(first.splitlines())} lines; has the store heading: {'PRODUCT STORE' in first}"))

        session.call(
            "browser_click",
            {"element": "the first product card title", "target": ".card-title a"},
        )
        session.call("browser_wait_for", {"time": 2})
        steps.append(("browser_click", "opened the first product"))

        second = text_of(session.call("browser_snapshot", label="browser_snapshot after click"))
        steps.append(
            (
                "browser_snapshot after click",
                "product page on screen: "
                f"{'prod.html' in second}, price visible: {'$' in second}",
            )
        )

        screenshot = session.call("browser_take_screenshot")
        images = [part for part in (screenshot.get("result") or {}).get("content", []) if part.get("type") == "image"]
        steps.append(("browser_take_screenshot", f"returned a {images[0]['mimeType']} image" if images else "no image"))

        for entry in transcript:
            if entry["direction"] != "response":
                continue
            match = __import__("re").search(r"```js(.*?)```", json.dumps(entry["body"]), __import__("re").S)
            if match:
                snippets.append(match.group(1).replace("\\n", "\n").replace('\\"', '"').strip())
        steps.append(("Playwright code returned by the server", f"{len(snippets)} snippets"))
    finally:
        session.close()

    lines = [
        "# MCP session transcript",
        "",
        f"Captured by `python scripts/mcp_explore.py` on {datetime.now(timezone.utc).isoformat()}.",
        "The script starts the real `@playwright/mcp` server over stdio, speaks JSON-RPC to it,",
        "and records what came back. Nothing here is hand-written.",
        "",
        "## What the session did",
        "",
        *[f"- **{step}**: {detail}" for step, detail in steps],
        "",
        "## Playwright code the server returned for each action",
        "",
        "These are the snippets an agent copies into a spec after exploring with MCP.",
        "",
        "```python",
        "# The server returns JavaScript; the calls map one to one onto the Python API:",
        *[f"# {snippet.splitlines()[0]}" if snippet else "" for snippet in snippets],
        "```",
        "",
        "## Raw JSON-RPC (truncated per message)",
        "",
        *[
            f"- {entry['direction']} **{entry['label']}**: `{(json.dumps(entry['body'])[:700])}`"
            for entry in transcript
        ],
        "",
    ]

    out = Path("docs/mcp-session.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(f"{step}: {detail[:150]}" for step, detail in steps))
    return 0


if __name__ == "__main__":
    sys.exit(main())
