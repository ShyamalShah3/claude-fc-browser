"""
Reading tools for browser automation.

Provides MCP tools for reading page content, element details,
and capturing screenshots.
"""

import base64
import json
import os
import time
from pathlib import Path
from typing import Any

from claude_fc.browser import browser

# Directory to save screenshots
SCREENSHOT_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "screenshots"

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "browser_read_page",
        "description": (
            "Read the content of the current page. Returns the full text content "
            "by default, or the HTML if format='html'. Useful for understanding "
            "what is currently displayed in the browser."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "format": {
                    "type": "string",
                    "description": (
                        "Output format: 'text' for innerText (default), "
                        "'html' for outerHTML."
                    ),
                    "default": "text",
                    "enum": ["text", "html"],
                },
            },
        },
    },
    {
        "name": "browser_read_element",
        "description": (
            "Read detailed information about a specific element. Returns the "
            "element's text content, innerHTML, attributes, and bounding "
            "rectangle (position/size on screen)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "selector": {
                    "type": "string",
                    "description": "CSS selector for the element to read.",
                },
            },
            "required": ["selector"],
        },
    },
    {
        "name": "browser_screenshot",
        "description": (
            "Capture a screenshot of the current browser viewport. "
            "Returns a JPEG image inline by default. Use the quality parameter "
            "to balance clarity vs context usage (default 80, range 1-100). "
            "Use save_to_file=true to save to disk instead — this keeps "
            "context small during long sessions. You can view saved "
            "screenshots later using the Read tool on the returned file path."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "quality": {
                    "type": "integer",
                    "description": (
                        "JPEG quality from 1-100. Default 80 is a good balance. "
                        "Use 60 for faster context-light checks, 95 for fine detail."
                    ),
                    "default": 80,
                },
                "save_to_file": {
                    "type": "boolean",
                    "description": (
                        "If true, saves the screenshot to disk and returns "
                        "the file path instead of the image data. Use this "
                        "during long sessions to avoid filling up context. "
                        "Default: false (returns image inline)."
                    ),
                    "default": False,
                },
            },
        },
    },
    {
        "name": "browser_clear_screenshots",
        "description": (
            "Delete all saved screenshot files from disk to free up space. "
            "Also returns a reminder to use /compact in Claude Code to clear "
            "old inline screenshots from conversation context."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]

# Sentinel value so server.py knows to return ImageContent
SCREENSHOT_RESULT_KEY = "__screenshot__"


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    """Execute a reading tool and return the result as a string."""

    if name == "browser_read_page":
        fmt = arguments.get("format", "text")
        result = await browser.send_command("read_page", {"format": fmt})
        return json.dumps(result)

    elif name == "browser_read_element":
        result = await browser.send_command("read_element", {
            "selector": arguments["selector"],
        })
        return json.dumps(result)

    elif name == "browser_screenshot":
        save_to_file = arguments.get("save_to_file", False)
        quality = arguments.get("quality", 80)
        result = await browser.send_command("screenshot", {"quality": quality})
        image_data = result.get("image", result.get("result", {}).get("image", ""))
        image_format = result.get("format", "jpeg")
        url = result.get("url", result.get("result", {}).get("url", ""))

        if save_to_file:
            # Save to disk, return file path
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            timestamp = int(time.time())
            filename = f"screenshot_{timestamp}.{image_format}"
            filepath = SCREENSHOT_DIR / filename
            filepath.write_bytes(base64.b64decode(image_data))
            return json.dumps({
                "status": "ok",
                "saved_to": str(filepath),
                "url": url,
                "hint": (
                    f"Screenshot saved to {filepath}. "
                    "Use the Read tool to view it when needed."
                ),
            })
        else:
            # Return inline as ImageContent
            return json.dumps({
                SCREENSHOT_RESULT_KEY: True,
                "image": image_data,
                "mimeType": f"image/{image_format}",
                "url": url,
            })

    elif name == "browser_clear_screenshots":
        deleted = 0
        if SCREENSHOT_DIR.exists():
            for f in SCREENSHOT_DIR.iterdir():
                if f.suffix in (".png", ".jpeg", ".jpg"):
                    f.unlink()
                    deleted += 1
        return json.dumps({
            "status": "ok",
            "deleted_files": deleted,
            "hint": (
                f"Deleted {deleted} screenshot files from disk. "
                "To also clear inline screenshots from conversation context, "
                "use /compact in Claude Code."
            ),
        })

    raise ValueError(f"Unknown reading tool: {name}")
