"""
Control tools for browser automation.

Provides MCP tools for managing automation state (pause/resume),
checking connection status, waiting for user interaction, and
executing arbitrary JavaScript.
"""

from typing import Any

from claude_fc.browser import browser

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "browser_status",
        "description": (
            "Get the current status of the browser connection and automation. "
            "Returns whether the extension is connected, whether automation is "
            "paused, and the active URL."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "browser_pause",
        "description": (
            "Pause automation. While paused, no tool commands will be sent to "
            "the browser. The user can interact with the browser manually."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "browser_resume",
        "description": "Resume automation after it has been paused.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "browser_wait_for_user",
        "description": (
            "Display a message to the user via the Chrome extension and wait "
            "for them to click 'Resume'. Use this when the automation needs "
            "the user to do something manually (e.g. solve a CAPTCHA, log in)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": (
                        "The message to display to the user, explaining what "
                        "they need to do before clicking Resume."
                    ),
                },
            },
            "required": ["message"],
        },
    },
    {
        "name": "browser_evaluate",
        "description": (
            "Execute JavaScript code in the context of the current page and "
            "return the result. Use this for custom logic that isn't covered "
            "by other tools. The code should be a valid JavaScript expression "
            "or statement block."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": (
                        "JavaScript code to execute in the page. "
                        "Example: 'document.title' or "
                        "'document.querySelectorAll(\".item\").length'"
                    ),
                },
            },
            "required": ["code"],
        },
    },
]

# Tools that should NOT check pause state before executing
BYPASS_PAUSE_CHECK = {"browser_status", "browser_pause", "browser_resume"}


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    """Execute a control tool and return the result as a string."""
    import json

    if name == "browser_status":
        return json.dumps({
            "connected": browser.is_connected(),
            "paused": browser.is_paused(),
            "activeUrl": browser.active_url,
        })

    elif name == "browser_pause":
        browser.set_paused(True)
        await browser.send_command("pause")
        return json.dumps({"status": "ok", "paused": True})

    elif name == "browser_resume":
        browser.set_paused(False)
        await browser.send_command("resume")
        return json.dumps({"status": "ok", "paused": False})

    elif name == "browser_wait_for_user":
        message = arguments["message"]
        # Tell extension to show the message and wait for the user
        result = await browser.send_command("wait_for_user", {"message": message})
        return json.dumps({"status": "ok", "userResumed": True, "result": result})

    elif name == "browser_evaluate":
        code = arguments["code"]
        result = await browser.send_command("evaluate", {"code": code})
        return json.dumps(result)

    raise ValueError(f"Unknown control tool: {name}")
