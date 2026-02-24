"""
EasySBC domain tools.

Provides an MCP tool that looks up SBC solutions on easysbc.io.
"""

import asyncio
import json
import random
from typing import Any

from claude_fc.browser import browser

EASYSBC_URL = "https://www.easysbc.io"

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "fc_get_sbc_solution",
        "description": (
            "Look up an SBC (Squad Building Challenge) solution on easysbc.io. "
            "Opens the site, searches for the SBC by name, and returns the "
            "cheapest solution with the required players and their prices."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "sbc_name": {
                    "type": "string",
                    "description": (
                        "The name of the SBC to look up (e.g. 'Born Abroad', "
                        "'Around the World')."
                    ),
                },
            },
            "required": ["sbc_name"],
        },
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _human_delay(low: float = 1.0, high: float = 3.0) -> None:
    await asyncio.sleep(random.uniform(low, high))


async def _find_or_open_easysbc_tab() -> int | None:
    """Return the tab ID of an existing EasySBC tab, or open a new one."""
    tabs_result = await browser.send_command("get_tabs")
    tabs = tabs_result.get("tabs", tabs_result) if isinstance(tabs_result, dict) else tabs_result
    if isinstance(tabs, list):
        for tab in tabs:
            if "easysbc.io" in tab.get("url", ""):
                await browser.send_command("switch_tab", {"tabId": tab["id"]})
                return tab["id"]

    # Open a new tab
    await browser.send_command("evaluate", {
        "code": f"window.open('{EASYSBC_URL}', '_blank')"
    })
    await _human_delay(2.0, 3.5)

    tabs_result = await browser.send_command("get_tabs")
    tabs = tabs_result.get("tabs", tabs_result) if isinstance(tabs_result, dict) else tabs_result
    if isinstance(tabs, list):
        for tab in tabs:
            if "easysbc.io" in tab.get("url", ""):
                await browser.send_command("switch_tab", {"tabId": tab["id"]})
                return tab["id"]
    return None


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

async def execute(name: str, arguments: dict[str, Any]) -> str:
    if name == "fc_get_sbc_solution":
        return await _get_sbc_solution(arguments["sbc_name"])
    raise ValueError(f"Unknown EasySBC tool: {name}")


async def _get_sbc_solution(sbc_name: str) -> str:
    """Search EasySBC for an SBC and scrape the cheapest solution."""

    tab_id = await _find_or_open_easysbc_tab()
    if tab_id is None:
        return json.dumps({"status": "error", "message": "Could not open EasySBC tab."})

    # Navigate to the SBC challenges page
    await browser.send_command("navigate", {"url": f"{EASYSBC_URL}/fc25/sbcs"})
    await _human_delay(2.0, 4.0)

    # Search for the SBC
    await browser.send_command("wait_for_element", {
        "selector": 'input[type="search"], input[placeholder*="Search"], .search-input',
        "timeout": 10,
    })
    await browser.send_command("type", {
        "selector": 'input[type="search"], input[placeholder*="Search"], .search-input',
        "text": sbc_name,
        "clear": True,
    })
    await _human_delay(1.5, 2.5)

    # Click the first matching SBC result
    await browser.send_command("click", {
        "selector": ".sbc-card:first-child, .sbc-item:first-child, .challenge-card:first-child",
    })
    await _human_delay(2.0, 3.5)

    # Look for the cheapest solution / first solution tab
    try:
        await browser.send_command("wait_for_element", {
            "selector": ".solution-card, .player-slot, .squad-slot",
            "timeout": 10,
        })
    except Exception:
        return json.dumps({
            "status": "error",
            "message": f"Could not find solutions for SBC '{sbc_name}'.",
        })

    await _human_delay(1.0, 2.0)

    # Scrape the solution
    result = await browser.send_command("evaluate", {"code": """
        (function() {
            const players = [];
            const slots = document.querySelectorAll(
                '.player-slot, .squad-slot, .solution-player'
            );
            slots.forEach(slot => {
                const name = slot.querySelector(
                    '.player-name, .name'
                )?.textContent?.trim() || '';
                const rating = slot.querySelector(
                    '.player-rating, .rating'
                )?.textContent?.trim() || '';
                const position = slot.querySelector(
                    '.player-position, .position'
                )?.textContent?.trim() || '';
                const price = slot.querySelector(
                    '.player-price, .price'
                )?.textContent?.trim() || '0';

                if (name) {
                    players.push({
                        name,
                        rating,
                        position,
                        price: price.replace(/,/g, ''),
                    });
                }
            });

            // Try to get total cost
            const totalEl = document.querySelector(
                '.total-cost, .solution-cost, .solution-price'
            );
            const totalCost = totalEl ? totalEl.textContent.trim() : '';

            // SBC requirements
            const reqEls = document.querySelectorAll(
                '.requirement, .sbc-requirement, .req-item'
            );
            const requirements = [];
            reqEls.forEach(el => {
                requirements.push(el.textContent.trim());
            });

            return JSON.stringify({
                players,
                totalCost,
                requirements,
            });
        })()
    """})

    solution_data = json.loads(result.get("result", "{}"))

    return json.dumps({
        "status": "ok",
        "sbcName": sbc_name,
        "totalCost": solution_data.get("totalCost", "unknown"),
        "requirements": solution_data.get("requirements", []),
        "players": solution_data.get("players", []),
    })
