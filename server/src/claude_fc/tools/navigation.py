"""
Navigation tools for browser automation.

Provides MCP tools for navigating between URLs and managing tabs.
"""

from typing import Any

from claude_fc.browser import browser

# ---------------------------------------------------------------------------
# Tool definitions (exposed to Claude Code via MCP)
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "browser_navigate",
        "description": (
            "Navigate the active browser tab to the given URL. "
            "Waits for the page to finish loading before returning."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "The URL to navigate to (e.g. 'https://www.ea.com').",
                },
            },
            "required": ["url"],
        },
    },
    {
        "name": "browser_new_tab",
        "description": (
            "Open a new browser tab, optionally navigating to a URL. "
            "The new tab becomes the active tab. If no URL is provided, "
            "opens a blank tab."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": (
                        "Optional URL to open in the new tab. "
                        "If omitted, opens a blank tab."
                    ),
                },
            },
        },
    },
    {
        "name": "browser_close_tab",
        "description": (
            "Close a browser tab by its tab ID. If no tab ID is provided, "
            "closes the currently active tab."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tab_id": {
                    "type": "integer",
                    "description": (
                        "The ID of the tab to close. If omitted, closes the active tab."
                    ),
                },
            },
        },
    },
    {
        "name": "browser_search",
        "description": (
            "Search the web using Google. Opens a new tab with Google search results "
            "for the given query. Useful for looking up information, finding websites, "
            "or researching player prices."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query (e.g. 'futbin Mbappé price', 'easysbc cheapest SBC').",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "browser_get_url",
        "description": "Get the URL of the currently active browser tab.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "browser_get_tabs",
        "description": (
            "List all open browser tabs. Returns an array of objects, each "
            "containing the tab's id, url, and title."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "browser_switch_tab",
        "description": "Switch to a specific browser tab by its tab ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tab_id": {
                    "type": "integer",
                    "description": "The ID of the tab to switch to (from browser_get_tabs).",
                },
            },
            "required": ["tab_id"],
        },
    },
]


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    """Execute a navigation tool and return the result as a string."""
    import json
    from urllib.parse import quote_plus

    if name == "browser_navigate":
        url = arguments["url"]
        result = await browser.send_command("navigate", {"url": url})
        browser.active_url = url
        return json.dumps({"status": "ok", "url": url, "result": result})

    elif name == "browser_new_tab":
        url = arguments.get("url")
        result = await browser.send_command("new_tab", {"url": url})
        if url:
            browser.active_url = url
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_close_tab":
        tab_id = arguments.get("tab_id")
        result = await browser.send_command("close_tab", {"tabId": tab_id})
        return json.dumps({"status": "ok", "result": result})

    elif name == "browser_search":
        query = arguments["query"]
        search_url = f"https://www.google.com/search?q={quote_plus(query)}"
        result = await browser.send_command("new_tab", {"url": search_url})
        browser.active_url = search_url
        return json.dumps({"status": "ok", "query": query, "url": search_url, "result": result})

    elif name == "browser_get_url":
        result = await browser.send_command("get_url")
        return json.dumps(result)

    elif name == "browser_get_tabs":
        result = await browser.send_command("get_tabs")
        return json.dumps(result)

    elif name == "browser_switch_tab":
        tab_id = arguments["tab_id"]
        result = await browser.send_command("switch_tab", {"tabId": tab_id})
        return json.dumps({"status": "ok", "tabId": tab_id, "result": result})

    raise ValueError(f"Unknown navigation tool: {name}")
