"""
Interaction tools for browser automation.

Provides MCP tools for clicking, typing, scrolling, selecting,
keyboard input, hovering, and coordinate-based clicking.
"""

import json
from typing import Any

from claude_fc.browser import browser

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "browser_click",
        "description": (
            "Click an element on the page. The selector can be a CSS selector "
            "(e.g. '#buy-btn', '.price') or a text selector using the format "
            "'text:Click Me' to click by visible text content."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "selector": {
                    "type": "string",
                    "description": (
                        "CSS selector or 'text:...' to match by visible text. "
                        "Examples: '#submit', '.card-item', 'text:Buy Now'."
                    ),
                },
            },
            "required": ["selector"],
        },
    },
    {
        "name": "browser_click_at",
        "description": (
            "Click at specific x,y pixel coordinates on the page. "
            "Useful as a fallback when CSS selectors and text matching fail, "
            "or for clicking precise locations on complex UIs like canvas elements."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {
                    "type": "integer",
                    "description": "X coordinate in pixels from the left edge of the viewport.",
                },
                "y": {
                    "type": "integer",
                    "description": "Y coordinate in pixels from the top edge of the viewport.",
                },
                "double_click": {
                    "type": "boolean",
                    "description": "If true, perform a double-click instead of single click. Default: false.",
                    "default": False,
                },
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "browser_hover",
        "description": (
            "Hover over an element to trigger tooltips, dropdown menus, or hover states. "
            "The selector can be a CSS selector or 'text:...' for text matching."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "selector": {
                    "type": "string",
                    "description": (
                        "CSS selector or 'text:...' to match by visible text. "
                        "Examples: '.player-card', 'text:Mbappé'."
                    ),
                },
            },
            "required": ["selector"],
        },
    },
    {
        "name": "browser_type",
        "description": (
            "Type text into an input or textarea element. By default the field "
            "is cleared before typing. Set clear=false to append instead."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "selector": {
                    "type": "string",
                    "description": "CSS selector for the input element.",
                },
                "text": {
                    "type": "string",
                    "description": "The text to type into the element.",
                },
                "clear": {
                    "type": "boolean",
                    "description": "Whether to clear the field first (default: true).",
                    "default": True,
                },
            },
            "required": ["selector", "text"],
        },
    },
    {
        "name": "browser_press_key",
        "description": (
            "Press a keyboard key or key combination. Useful for pressing Enter, "
            "Tab, Escape, arrow keys, or shortcuts like Ctrl+A. If a selector is "
            "provided, the key is sent to that element; otherwise to the active element."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "key": {
                    "type": "string",
                    "description": (
                        "The key to press. Examples: 'Enter', 'Tab', 'Escape', "
                        "'ArrowDown', 'ArrowUp', 'Backspace', 'Delete', 'Space', "
                        "'a', '1'. For key combos use '+': 'Control+a', 'Shift+Tab'."
                    ),
                },
                "selector": {
                    "type": "string",
                    "description": (
                        "Optional CSS selector for the element to send the key to. "
                        "If omitted, sends to the currently focused element."
                    ),
                },
            },
            "required": ["key"],
        },
    },
    {
        "name": "browser_scroll",
        "description": (
            "Scroll the page or a specific element. Direction can be 'up', "
            "'down', 'left', or 'right'."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "direction": {
                    "type": "string",
                    "description": "Scroll direction: 'up', 'down', 'left', or 'right'.",
                    "default": "down",
                    "enum": ["up", "down", "left", "right"],
                },
                "amount": {
                    "type": "integer",
                    "description": "Number of pixels to scroll (default: 500).",
                    "default": 500,
                },
                "selector": {
                    "type": "string",
                    "description": (
                        "Optional CSS selector of a scrollable element. "
                        "If omitted, scrolls the page."
                    ),
                },
            },
        },
    },
    {
        "name": "browser_select",
        "description": "Select an option from a <select> dropdown element.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "selector": {
                    "type": "string",
                    "description": "CSS selector for the <select> element.",
                },
                "value": {
                    "type": "string",
                    "description": "The value attribute of the option to select.",
                },
            },
            "required": ["selector", "value"],
        },
    },
    {
        "name": "browser_click_iframe",
        "description": (
            "Click an element inside an iframe. First identifies the iframe by "
            "its selector, then clicks the element within it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "iframe_selector": {
                    "type": "string",
                    "description": "CSS selector for the iframe element (e.g. '#game-frame', 'iframe.main').",
                },
                "selector": {
                    "type": "string",
                    "description": (
                        "CSS selector or 'text:...' for the element inside the iframe to click."
                    ),
                },
            },
            "required": ["iframe_selector", "selector"],
        },
    },
    {
        "name": "browser_read_iframe",
        "description": (
            "Read the text content or HTML of an iframe's document. "
            "Useful for interacting with content embedded in iframes."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "iframe_selector": {
                    "type": "string",
                    "description": "CSS selector for the iframe element.",
                },
                "format": {
                    "type": "string",
                    "description": "Output format: 'text' for innerText (default), 'html' for innerHTML.",
                    "default": "text",
                    "enum": ["text", "html"],
                },
            },
            "required": ["iframe_selector"],
        },
    },
]


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    """Execute an interaction tool and return the result as a string."""

    if name == "browser_click":
        result = await browser.send_command("click", {
            "selector": arguments["selector"],
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_click_at":
        result = await browser.send_command("click_at", {
            "x": arguments["x"],
            "y": arguments["y"],
            "doubleClick": arguments.get("double_click", False),
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_hover":
        result = await browser.send_command("hover", {
            "selector": arguments["selector"],
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_type":
        result = await browser.send_command("type", {
            "selector": arguments["selector"],
            "text": arguments["text"],
            "clear": arguments.get("clear", True),
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_press_key":
        result = await browser.send_command("press_key", {
            "key": arguments["key"],
            "selector": arguments.get("selector"),
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_scroll":
        result = await browser.send_command("scroll", {
            "direction": arguments.get("direction", "down"),
            "amount": arguments.get("amount", 500),
            "selector": arguments.get("selector"),
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_select":
        result = await browser.send_command("select", {
            "selector": arguments["selector"],
            "value": arguments["value"],
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_click_iframe":
        result = await browser.send_command("click_iframe", {
            "iframeSelector": arguments["iframe_selector"],
            "selector": arguments["selector"],
        })
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_read_iframe":
        result = await browser.send_command("read_iframe", {
            "iframeSelector": arguments["iframe_selector"],
            "format": arguments.get("format", "text"),
        })
        return json.dumps(result)

    raise ValueError(f"Unknown interaction tool: {name}")
