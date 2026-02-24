"""
Price cache with TTL for FUTBIN player prices.

Caches prices to a JSON file so repeated lookups within a short window
do not require re-scraping FUTBIN.
"""

import json
import logging
import os
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)

DATA_DIR = os.path.join(
    os.path.dirname(__file__), os.pardir, os.pardir, os.pardir, os.pardir,
    "data",
)
DATA_DIR = os.path.normpath(DATA_DIR)
PRICE_CACHE_PATH = os.path.join(DATA_DIR, "price_cache.json")

DEFAULT_TTL_SECONDS = 15 * 60  # 15 minutes


class PriceCache:
    """Simple key-value cache with per-entry TTL, backed by a JSON file."""

    def __init__(
        self,
        path: str = PRICE_CACHE_PATH,
        ttl: float = DEFAULT_TTL_SECONDS,
    ) -> None:
        self._path = path
        self._ttl = ttl
        self._cache: dict[str, dict[str, Any]] = {}
        self._load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        if os.path.exists(self._path):
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
                logger.info("Loaded %d cached prices.", len(self._cache))
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Failed to load price cache: %s", exc)
                self._cache = {}
        else:
            self._cache = {}

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(self._cache, f, indent=2, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_price(self, player_name: str) -> Optional[dict[str, Any]]:
        """Return cached price data for *player_name*, or None if missing/stale.

        The returned dict contains at least ``price`` and ``timestamp``.
        """
        key = self._normalise_key(player_name)
        entry = self._cache.get(key)
        if entry is None:
            return None
        if self.is_stale(player_name):
            return None
        return entry

    def set_price(self, player_name: str, price: int | float, extra: dict[str, Any] | None = None) -> None:
        """Store a price for *player_name* with the current timestamp."""
        key = self._normalise_key(player_name)
        entry: dict[str, Any] = {
            "player_name": player_name,
            "price": price,
            "timestamp": time.time(),
        }
        if extra:
            entry.update(extra)
        self._cache[key] = entry
        self._save()

    def is_stale(self, player_name: str) -> bool:
        """Return True if the cached entry for *player_name* has expired."""
        key = self._normalise_key(player_name)
        entry = self._cache.get(key)
        if entry is None:
            return True
        age = time.time() - entry.get("timestamp", 0)
        return age > self._ttl

    def clear_stale(self) -> int:
        """Remove all stale entries. Returns the number of entries removed."""
        stale_keys = [k for k in self._cache if self.is_stale(self._cache[k].get("player_name", k))]
        for k in stale_keys:
            del self._cache[k]
        if stale_keys:
            self._save()
        return len(stale_keys)

    def clear(self) -> None:
        """Remove all cached entries."""
        self._cache.clear()
        self._save()

    def all_prices(self) -> dict[str, dict[str, Any]]:
        """Return a copy of the full cache (including stale entries)."""
        return dict(self._cache)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _normalise_key(name: str) -> str:
        return name.strip().lower()


# Module-level singleton
price_cache = PriceCache()
