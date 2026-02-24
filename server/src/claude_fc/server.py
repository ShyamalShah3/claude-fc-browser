"""
MCP server for EA FC browser automation.

This is the main entry point. It runs:
  1. A WebSocket server (port 7865) that the Chrome extension connects to.
  2. An MCP server over stdio that Claude Code talks to.

Usage:
    python -m claude_fc          # via __main__.py
    python -m claude_fc.server   # directly
"""

import asyncio
import json
import logging
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent, ImageContent

from claude_fc.browser import browser
from claude_fc.tools import navigation, interaction, reading, waiting, control
from claude_fc.domains import ea_webapp, futbin, easysbc

# Log to stderr only — stdout is reserved for MCP JSON-RPC protocol
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Collect all tool modules in registration order
# ---------------------------------------------------------------------------

_TOOL_MODULES: list[tuple[str, Any]] = [
    ("navigation", navigation),
    ("interaction", interaction),
    ("reading", reading),
    ("waiting", waiting),
    ("control", control),
    ("ea_webapp", ea_webapp),
    ("futbin", futbin),
    ("easysbc", easysbc),
]

# Build a flat lookup: tool_name -> module
_TOOL_REGISTRY: dict[str, Any] = {}
_ALL_TOOL_DEFS: list[Tool] = []

for _label, _mod in _TOOL_MODULES:
    for tool_def in _mod.TOOLS:
        _TOOL_REGISTRY[tool_def["name"]] = _mod
        _ALL_TOOL_DEFS.append(Tool(
            name=tool_def["name"],
            description=tool_def.get("description", ""),
            inputSchema=tool_def.get("inputSchema", {"type": "object", "properties": {}}),
        ))

# Names that bypass the pause and connection checks
_BYPASS_PAUSE = getattr(control, "BYPASS_PAUSE_CHECK", set())
_BYPASS_CONNECTION = {"browser_status"}

# ---------------------------------------------------------------------------
# MCP server setup
# ---------------------------------------------------------------------------

server = Server("claude-fc-browser")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """Return the full catalogue of available tools."""
    return _ALL_TOOL_DEFS


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any] | None) -> list[TextContent]:
    """Dispatch a tool call to the appropriate module.

    Before executing, the handler checks:
      - Whether the Chrome extension is connected (unless the tool is exempt).
      - Whether automation is paused (unless the tool is exempt).
    """
    arguments = arguments or {}

    # Pre-flight checks
    if name not in _BYPASS_CONNECTION:
        if not browser.is_connected():
            return [TextContent(
                type="text",
                text=json.dumps({
                    "error": "Chrome extension is not connected. "
                    "Please open Chrome and ensure the Claude FC extension is running.",
                }),
            )]

    if name not in _BYPASS_PAUSE:
        if browser.is_paused():
            return [TextContent(
                type="text",
                text=json.dumps({
                    "error": "Automation is paused. Call browser_resume to continue.",
                }),
            )]

    # Find and execute
    module = _TOOL_REGISTRY.get(name)
    if module is None:
        return [TextContent(
            type="text",
            text=json.dumps({"error": f"Unknown tool: {name}"}),
        )]

    try:
        result = await module.execute(name, arguments)
        # Check if this is a screenshot result that should return ImageContent
        try:
            parsed = json.loads(result)
            if isinstance(parsed, dict) and parsed.get("__screenshot__"):
                return [
                    ImageContent(
                        type="image",
                        data=parsed["image"],
                        mimeType=parsed.get("mimeType", "image/jpeg"),
                    ),
                    TextContent(
                        type="text",
                        text=json.dumps({"url": parsed.get("url", "")}),
                    ),
                ]
        except (json.JSONDecodeError, KeyError):
            pass
        return [TextContent(type="text", text=result)]
    except (ConnectionError, TimeoutError, RuntimeError) as exc:
        logger.exception("Tool %s failed", name)
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}),
        )]
    except Exception as exc:
        logger.exception("Unexpected error in tool %s", name)
        return [TextContent(
            type="text",
            text=json.dumps({"error": f"Unexpected error: {exc}"}),
        )]


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

async def main() -> None:
    """Run both the WebSocket server and the MCP stdio server concurrently."""
    logger.info("Starting Claude FC Browser MCP server...")

    # Start the WebSocket server as a background task
    ws_task = asyncio.create_task(browser.run_websocket_server())

    try:
        async with stdio_server() as (read_stream, write_stream):
            logger.info("MCP server ready (stdio transport).")
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options(),
            )
    finally:
        ws_task.cancel()
        try:
            await ws_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    asyncio.run(main())
