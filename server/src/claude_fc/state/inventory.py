"""
Player inventory state management.

Tracks club players locally in a JSON file so the MCP server can
reference the inventory without re-scraping the entire club every time.
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

DATA_DIR = os.path.join(
    os.path.dirname(__file__), os.pardir, os.pardir, os.pardir, os.pardir,
    "data",
)
DATA_DIR = os.path.normpath(DATA_DIR)
INVENTORY_PATH = os.path.join(DATA_DIR, "inventory.json")


class PlayerInventory:
    """Persistent store of club players, backed by a JSON file."""

    def __init__(self, path: str = INVENTORY_PATH) -> None:
        self._path = path
        self._players: list[dict[str, Any]] = []
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        """Load inventory from disk."""
        if os.path.exists(self._path):
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._players = data.get("players", [])
                logger.info("Loaded %d players from inventory.", len(self._players))
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Failed to load inventory: %s", exc)
                self._players = []
        else:
            self._players = []

    def _save(self) -> None:
        """Persist inventory to disk."""
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(
                {"players": self._players, "updated_at": _now_iso()},
                f,
                indent=2,
                ensure_ascii=False,
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_player(self, player: dict[str, Any]) -> dict[str, Any]:
        """Add a player to the inventory.

        The player dict should contain at least ``name`` and ``rating``.
        A unique ``id`` is generated if not provided.
        """
        if "id" not in player:
            player["id"] = _next_id(self._players)
        player.setdefault("added_at", _now_iso())
        self._players.append(player)
        self._save()
        return player

    def remove_player(self, player_id: int | str) -> Optional[dict[str, Any]]:
        """Remove a player by ID. Returns the removed player or None."""
        player_id = int(player_id)
        for i, p in enumerate(self._players):
            if int(p.get("id", -1)) == player_id:
                removed = self._players.pop(i)
                self._save()
                return removed
        return None

    def get_all_players(self) -> list[dict[str, Any]]:
        """Return a copy of all players in the inventory."""
        return list(self._players)

    def search_player(self, query: str) -> list[dict[str, Any]]:
        """Search players by name (case-insensitive substring match)."""
        q = query.lower()
        return [p for p in self._players if q in p.get("name", "").lower()]

    def update_player(self, player_id: int | str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        """Update fields on an existing player. Returns updated player or None."""
        player_id = int(player_id)
        for p in self._players:
            if int(p.get("id", -1)) == player_id:
                p.update(updates)
                p["updated_at"] = _now_iso()
                self._save()
                return p
        return None

    def clear(self) -> None:
        """Remove all players."""
        self._players.clear()
        self._save()

    def __len__(self) -> int:
        return len(self._players)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _next_id(players: list[dict]) -> int:
    if not players:
        return 1
    return max(int(p.get("id", 0)) for p in players) + 1


# Module-level singleton
inventory = PlayerInventory()
