"""
FUTBIN domain tools.

Provides MCP tools that look up player market prices on futbin.com.
Single lookups use screenshot, batch lookups use parallel DOM text reading.
"""

import asyncio
import json
import random
from typing import Any
from urllib.parse import quote_plus

from claude_fc.browser import browser
from claude_fc.tools.reading import SCREENSHOT_RESULT_KEY

FUTBIN_SEARCH_URL = "https://www.futbin.com/26/players?page=1&search="

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "fc_lookup_price",
        "description": (
            "Look up a single player's price on FUTBIN. Navigates to the "
            "FUTBIN search results page for the player's last name and "
            "returns a screenshot of the results table. The table shows "
            "matching players with their rating, position, card type, and "
            "current price. Read the price from the screenshot. If the "
            "correct card is not visible, use browser_scroll to scroll down "
            "and browser_screenshot to take another screenshot."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": (
                        "The player's LAST NAME only for faster search "
                        "(e.g. 'Rovella', 'Hatate', 'Moreno')."
                    ),
                },
                "rating": {
                    "type": "integer",
                    "description": (
                        "The player's overall rating (e.g. 81). Used to "
                        "identify the correct card in the results table."
                    ),
                },
            },
            "required": ["player_name", "rating"],
        },
    },
    {
        "name": "fc_lookup_prices",
        "description": (
            "Look up prices for MULTIPLE players on FUTBIN in parallel. "
            "Opens a separate tab for each player, loads all pages "
            "concurrently, reads the page text from all tabs without "
            "switching, then closes the tabs. Returns the table text "
            "for each player so you can read their prices. "
            "Much faster than looking up players one at a time."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "players": {
                    "type": "array",
                    "description": "Array of players to look up.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "player_name": {
                                "type": "string",
                                "description": (
                                    "The player's LAST NAME only "
                                    "(e.g. 'Rovella', 'Hatate')."
                                ),
                            },
                            "rating": {
                                "type": "integer",
                                "description": "The player's overall rating (e.g. 81).",
                            },
                        },
                        "required": ["player_name", "rating"],
                    },
                },
            },
            "required": ["players"],
        },
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _human_delay(low: float = 0.5, high: float = 1.5) -> None:
    await asyncio.sleep(random.uniform(low, high))


async def _find_or_open_futbin_tab() -> int | None:
    """Return the tab ID of an existing FUTBIN tab, or open a new one."""
    tabs_result = await browser.send_command("get_tabs")
    tabs = tabs_result if isinstance(tabs_result, list) else tabs_result.get("tabs", tabs_result)
    if isinstance(tabs, list):
        for tab in tabs:
            if "futbin.com" in tab.get("url", ""):
                return tab["id"]
    return None


def _unwrap(raw: dict) -> dict:
    """Unwrap the nested result from WebSocket response."""
    if isinstance(raw, dict) and "result" in raw and isinstance(raw["result"], dict):
        return raw["result"]
    return raw


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    if name == "fc_lookup_price":
        return await _lookup_price(
            arguments["player_name"],
            arguments["rating"],
        )
    elif name == "fc_lookup_prices":
        return await _lookup_prices(arguments["players"])
    raise ValueError(f"Unknown FUTBIN tool: {name}")


# ---------------------------------------------------------------------------
# Single player lookup (screenshot)
# ---------------------------------------------------------------------------

async def _lookup_price(player_name: str, rating: int) -> str:
    """Navigate to FUTBIN search results and return a screenshot."""

    # 1. Find an existing futbin tab or open a new one
    tab_id = await _find_or_open_futbin_tab()
    if tab_id:
        await browser.send_command("switch_tab", {"tabId": tab_id})
    else:
        result = await browser.send_command("new_tab", {"url": "about:blank"})
        tab_id = _unwrap(result).get("tabId")

    # 2. Navigate directly to the search results page
    search_url = f"{FUTBIN_SEARCH_URL}{quote_plus(player_name)}"
    await browser.send_command("navigate", {"url": search_url})
    await _human_delay(2.0, 3.0)

    # 3. Take a screenshot of the results table
    screenshot_result = _unwrap(await browser.send_command("screenshot", {"quality": 80}))
    image_data = screenshot_result.get("image", "")
    image_format = screenshot_result.get("format", "jpeg")

    if not image_data:
        return json.dumps({
            "status": "error",
            "message": "Failed to capture screenshot of FUTBIN results.",
        })

    return json.dumps({
        SCREENSHOT_RESULT_KEY: True,
        "image": image_data,
        "mimeType": f"image/{image_format}",
        "url": search_url,
    })


# ---------------------------------------------------------------------------
# Batch lookup (parallel DOM text, no screenshots, no tab switching)
# ---------------------------------------------------------------------------

async def _lookup_prices(players: list[dict]) -> str:
    """Open tabs for all players concurrently, read page text from each."""

    if not players:
        return json.dumps({"status": "error", "message": "No players provided."})

    # 1. Build search URLs
    urls = []
    for p in players:
        urls.append(f"{FUTBIN_SEARCH_URL}{quote_plus(p['player_name'])}")

    # 2. Open all tabs concurrently
    batch_result = _unwrap(await browser.send_command("batch_open_tabs", {
        "urls": urls,
    }))

    tabs = batch_result.get("tabs", [])
    if not tabs:
        return json.dumps({
            "status": "error",
            "message": "Failed to open FUTBIN tabs.",
        })

    # 3. Wait for pages to fully render
    await _human_delay(1.5, 2.5)

    # 4. Read page text from each tab (no tab switching needed!)
    results = []
    tab_ids_to_close = []

    for i, tab_info in enumerate(tabs):
        tab_id = tab_info.get("tabId")
        if not tab_id:
            continue

        tab_ids_to_close.append(tab_id)
        player = players[i] if i < len(players) else {}
        player_name = player.get("player_name", "")
        rating = player.get("rating", "")

        try:
            # Read page text directly — content script runs on background tab
            page_result = _unwrap(await browser.send_command("read_page", {
                "format": "text",
                "tabId": tab_id,
            }))
            page_text = page_result.get("content", "")

            # Trim to just the relevant table portion
            trimmed = _extract_table_text(page_text)

            results.append({
                "player": player_name,
                "rating": rating,
                "status": "ok",
                "url": urls[i] if i < len(urls) else "",
                "pageText": trimmed,
            })
        except Exception as exc:
            results.append({
                "player": player_name,
                "rating": rating,
                "status": "error",
                "error": str(exc),
            })

    # 5. Close all tabs
    for tab_id in tab_ids_to_close:
        try:
            await browser.send_command("close_tab", {"tabId": tab_id})
        except Exception:
            pass

    return json.dumps({
        "status": "ok",
        "count": len(results),
        "results": results,
    })


def _extract_table_text(page_text: str) -> str:
    """Extract the player table portion from the full page text."""
    lines = page_text.split("\n")
    start = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped in ("Name", "Player") or (stripped.isdigit() and 40 <= int(stripped) <= 99):
            start = max(0, i - 2)
            break

    table_lines = lines[start:start + 80]
    return "\n".join(line.strip() for line in table_lines if line.strip())[:3000]
