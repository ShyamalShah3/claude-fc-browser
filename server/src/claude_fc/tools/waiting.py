"""
Waiting tools for browser automation.

Provides MCP tools that block until a condition is met (element appears,
text becomes visible, etc.).
"""

from typing import Any

from claude_fc.browser import browser

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "browser_wait_for_element",
        "description": (
            "Wait for an element matching the given CSS selector to appear on "
            "the page. Returns once the element is found, or raises an error "
            "if the timeout is exceeded."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "selector": {
                    "type": "string",
                    "description": "CSS selector for the element to wait for.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Maximum seconds to wait (default: 10).",
                    "default": 10,
                },
            },
            "required": ["selector"],
        },
    },
    {
        "name": "browser_wait_for_text",
        "description": (
            "Wait for specific text to appear anywhere on the page. Returns "
            "once the text is found, or raises an error if the timeout is exceeded."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "The text to wait for.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Maximum seconds to wait (default: 10).",
                    "default": 10,
                },
            },
            "required": ["text"],
        },
    },
]


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    """Execute a waiting tool and return the result as a string."""
    import json

    if name == "browser_wait_for_element":
        timeout_s = arguments.get("timeout", 10)
        result = await browser.send_command("wait_for_element", {
            "selector": arguments["selector"],
            "timeout": timeout_s * 1000,  # extension expects milliseconds
        })
        return json.dumps({"status": "ok", "found": True, "result": result})

    elif name == "browser_wait_for_text":
        timeout_s = arguments.get("timeout", 10)
        result = await browser.send_command("wait_for_text", {
            "text": arguments["text"],
            "timeout": timeout_s * 1000,  # extension expects milliseconds
        })
        return json.dumps({"status": "ok", "found": True, "result": result})

    raise ValueError(f"Unknown waiting tool: {name}")
