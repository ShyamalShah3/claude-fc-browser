"""
EA Web App domain tools.

Higher-level MCP tools that compose core browser commands to automate
common tasks in the EA FC Ultimate Team Web App.
"""

import asyncio
import json
import random
from typing import Any

from claude_fc.browser import browser

EA_WEBAPP_URL = "https://www.ea.com/ea-sports-fc/ultimate-team/web-app/"

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "fc_read_transfer_list",
        "description": (
            "Read the EA FC transfer list by reading the page text directly. "
            "Returns the raw text content of the transfer list page so you "
            "can parse player names, ratings, positions, card types, and "
            "listing status. You must already be on the transfer list page."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "fc_list_player",
        "description": (
            "List a player for sale on the EA FC transfer market. The player "
            "must already be visible on the current page (e.g. the transfer list "
            "or unassigned items). This tool clicks the player by name, opens the "
            "listing panel, enters the start and BIN prices, and confirms the "
            "listing — all in one step."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "The name of the player to list (as shown on the card).",
                },
                "start_price": {
                    "type": "integer",
                    "description": "The starting bid price in coins.",
                },
                "bin_price": {
                    "type": "integer",
                    "description": "The buy-it-now price in coins.",
                },
            },
            "required": ["player_name", "start_price", "bin_price"],
        },
    },
    {
        "name": "fc_list_players_batch",
        "description": (
            "List multiple players for sale on the EA FC transfer market in "
            "sequence. All players must already be visible on the current page "
            "(e.g. the transfer list). For each player, clicks the card by name, "
            "opens the listing panel, sets the start and BIN prices, and confirms. "
            "Returns the result for each player (success or error)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "players": {
                    "type": "array",
                    "description": "Array of players to list, each with name and prices.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "player_name": {
                                "type": "string",
                                "description": "The name of the player (as shown on the card).",
                            },
                            "start_price": {
                                "type": "integer",
                                "description": "The starting bid price in coins.",
                            },
                            "bin_price": {
                                "type": "integer",
                                "description": "The buy-it-now price in coins.",
                            },
                        },
                        "required": ["player_name", "start_price", "bin_price"],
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

async def _human_delay(low: float = 1.0, high: float = 3.0) -> None:
    """Sleep for a random duration to mimic human behaviour."""
    await asyncio.sleep(random.uniform(low, high))


def _unwrap(raw: dict) -> dict:
    """Unwrap the nested result from WebSocket response."""
    if isinstance(raw, dict) and "result" in raw and isinstance(raw["result"], dict):
        return raw["result"]
    return raw


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    if name == "fc_read_transfer_list":
        return await _read_transfer_list()
    elif name == "fc_list_player":
        return await _list_player(
            arguments["player_name"],
            arguments["start_price"],
            arguments["bin_price"],
        )
    elif name == "fc_list_players_batch":
        return await _list_players_batch(arguments["players"])
    raise ValueError(f"Unknown EA webapp tool: {name}")


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

async def _read_transfer_list() -> str:
    """Read the transfer list page text directly from the DOM."""
    page_result = _unwrap(await browser.send_command("read_page", {"format": "text"}))
    page_text = page_result.get("content", "")

    if not page_text:
        return json.dumps({
            "status": "error",
            "message": "Could not read page text. Make sure you are on the transfer list page.",
        })

    return json.dumps({
        "status": "ok",
        "pageText": page_text,
    })


async def _list_player(player_name: str, start_price: int, bin_price: int) -> str:
    """Click a visible player, open the listing panel, set prices, and confirm."""

    # 1. Click the player card by name
    await browser.send_command("click", {"selector": f"text:{player_name}"})
    await _human_delay(0.8, 1.5)

    # 2. Click "List on Transfer Market" in the side panel
    await browser.send_command("click", {"selector": "text:List on Transfer Market"})
    await _human_delay(0.8, 1.5)

    # 3. Type start price into the start-price input
    start_selector = ".panelActions .panelActionRow:nth-child(2) input.ut-number-input-control"
    await browser.send_command("type", {
        "selector": start_selector,
        "text": str(start_price),
        "clear": True,
    })
    await _human_delay(0.3, 0.6)

    # Tab out to commit the value
    await browser.send_command("press_key", {"key": "Tab"})
    await _human_delay(0.3, 0.6)

    # 4. Type BIN price into the buy-now input
    bin_selector = ".panelActions .panelActionRow:nth-child(3) input.ut-number-input-control"
    await browser.send_command("type", {
        "selector": bin_selector,
        "text": str(bin_price),
        "clear": True,
    })
    await _human_delay(0.3, 0.6)

    # Tab out to commit the value
    await browser.send_command("press_key", {"key": "Tab"})
    await _human_delay(0.3, 0.6)

    # 5. Click "List for Transfer" to confirm
    await browser.send_command("click", {"selector": "text:List for Transfer"})
    await _human_delay(1.0, 2.0)

    return json.dumps({
        "status": "ok",
        "player": player_name,
        "startPrice": start_price,
        "binPrice": bin_price,
        "message": f"Listed {player_name} for {start_price}/{bin_price} coins.",
    })


async def _list_players_batch(players: list[dict]) -> str:
    """List multiple players sequentially, returning results for each."""
    results = []

    for i, p in enumerate(players):
        player_name = p["player_name"]
        start_price = p["start_price"]
        bin_price = p["bin_price"]

        try:
            # Click the player card by name
            await browser.send_command("click", {"selector": f"text:{player_name}"})
            await _human_delay(0.8, 1.5)

            # Click "List on Transfer Market"
            await browser.send_command("click", {"selector": "text:List on Transfer Market"})
            await _human_delay(0.8, 1.5)

            # Type start price
            start_selector = ".panelActions .panelActionRow:nth-child(2) input.ut-number-input-control"
            await browser.send_command("type", {
                "selector": start_selector,
                "text": str(start_price),
                "clear": True,
            })
            await _human_delay(0.3, 0.6)

            await browser.send_command("press_key", {"key": "Tab"})
            await _human_delay(0.3, 0.6)

            # Type BIN price
            bin_selector = ".panelActions .panelActionRow:nth-child(3) input.ut-number-input-control"
            await browser.send_command("type", {
                "selector": bin_selector,
                "text": str(bin_price),
                "clear": True,
            })
            await _human_delay(0.3, 0.6)

            await browser.send_command("press_key", {"key": "Tab"})
            await _human_delay(0.3, 0.6)

            # Confirm listing
            await browser.send_command("click", {"selector": "text:List for Transfer"})
            await _human_delay(1.0, 2.0)

            results.append({
                "player": player_name,
                "status": "listed",
                "startPrice": start_price,
                "binPrice": bin_price,
            })

        except Exception as exc:
            results.append({
                "player": player_name,
                "status": "error",
                "error": str(exc),
            })

    listed = sum(1 for r in results if r["status"] == "listed")
    failed = sum(1 for r in results if r["status"] == "error")

    return json.dumps({
        "status": "ok",
        "total": len(players),
        "listed": listed,
        "failed": failed,
        "results": results,
    })
