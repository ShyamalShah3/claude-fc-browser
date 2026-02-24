"""
Browser connection manager.

Manages a WebSocket connection to the Chrome extension and provides
a command-response abstraction for sending actions to the browser.
"""

import asyncio
import json
import logging
from uuid import uuid4
from typing import Any, Optional

import websockets
from websockets.asyncio.server import ServerConnection

logger = logging.getLogger(__name__)

WEBSOCKET_PORT = 7865
COMMAND_TIMEOUT = 30.0


class BrowserConnection:
    """Manages the WebSocket connection to the Chrome extension."""

    def __init__(self) -> None:
        self._ws: Optional[ServerConnection] = None
        self._paused: bool = False
        self._pending: dict[str, asyncio.Future[dict]] = {}
        self._connected_event: asyncio.Event = asyncio.Event()
        self._lock: asyncio.Lock = asyncio.Lock()
        self._active_url: Optional[str] = None

    # ------------------------------------------------------------------
    # Connection state
    # ------------------------------------------------------------------

    def is_connected(self) -> bool:
        """Return True if the Chrome extension is connected."""
        return self._ws is not None

    def is_paused(self) -> bool:
        """Return True if automation is paused."""
        return self._paused

    def set_paused(self, paused: bool) -> None:
        """Set the paused state."""
        self._paused = paused

    @property
    def active_url(self) -> Optional[str]:
        return self._active_url

    @active_url.setter
    def active_url(self, url: Optional[str]) -> None:
        self._active_url = url

    async def wait_for_connection(self, timeout: float = 30.0) -> None:
        """Block until the Chrome extension connects or *timeout* seconds elapse."""
        try:
            await asyncio.wait_for(self._connected_event.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            raise ConnectionError(
                "Timed out waiting for the Chrome extension to connect. "
                "Make sure the extension is installed and running."
            )

    # ------------------------------------------------------------------
    # Command interface
    # ------------------------------------------------------------------

    async def send_command(self, action: str, params: dict[str, Any] | None = None) -> dict:
        """Send a command to the extension and wait for the matching response.

        Parameters
        ----------
        action:
            The action name understood by the extension (e.g. ``"navigate"``).
        params:
            Optional dictionary of parameters for the action.

        Returns
        -------
        dict
            The ``data`` payload from the extension's response.

        Raises
        ------
        ConnectionError
            If the extension is not connected or disconnects during the command.
        TimeoutError
            If no response is received within ``COMMAND_TIMEOUT`` seconds.
        RuntimeError
            If the extension returns an error.
        """
        if not self.is_connected():
            raise ConnectionError(
                "Chrome extension is not connected. "
                "Please open Chrome and ensure the extension is active."
            )

        command_id = str(uuid4())
        message = {"id": command_id, "action": action}
        if params:
            message["params"] = params

        loop = asyncio.get_running_loop()
        future: asyncio.Future[dict] = loop.create_future()
        self._pending[command_id] = future

        try:
            async with self._lock:
                assert self._ws is not None
                await self._ws.send(json.dumps(message))

            result = await asyncio.wait_for(future, timeout=COMMAND_TIMEOUT)

            if result.get("error"):
                raise RuntimeError(
                    f"Extension returned an error for '{action}': {result['error']}"
                )

            return result.get("data", result)

        except asyncio.TimeoutError:
            raise TimeoutError(
                f"Command '{action}' timed out after {COMMAND_TIMEOUT}s. "
                "The extension may be unresponsive."
            )
        except websockets.exceptions.ConnectionClosed:
            raise ConnectionError(
                "Chrome extension disconnected while executing "
                f"command '{action}'."
            )
        finally:
            self._pending.pop(command_id, None)

    # ------------------------------------------------------------------
    # WebSocket server
    # ------------------------------------------------------------------

    async def _handle_message(self, raw: str) -> None:
        """Route an incoming message from the extension."""
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Received non-JSON message from extension: %s", raw[:200])
            return

        # Status / event messages from the extension
        if msg.get("type") == "status":
            if "paused" in msg:
                self._paused = msg["paused"]
            if "url" in msg:
                self._active_url = msg["url"]
            logger.debug("Status update: %s", msg)
            return

        # Response to a pending command
        command_id = msg.get("id")
        if command_id and command_id in self._pending:
            future = self._pending[command_id]
            if not future.done():
                future.set_result(msg)
            return

        logger.debug("Unhandled message: %s", msg)

    async def _connection_handler(self, ws: ServerConnection) -> None:
        """Handle a single WebSocket connection from the extension."""
        if self._ws is not None:
            logger.info("New extension connection replacing existing one.")
            try:
                await self._ws.close()
            except Exception:
                pass
            # Cancel any pending futures from old connection
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(
                        ConnectionError("Extension reconnected; previous connection dropped.")
                    )
            self._pending.clear()

        self._ws = ws
        self._connected_event.set()
        logger.info("Chrome extension connected from %s", ws.remote_address)

        try:
            async for raw_message in ws:
                await self._handle_message(str(raw_message))
        except websockets.exceptions.ConnectionClosed:
            logger.info("Chrome extension disconnected.")
        finally:
            if self._ws is ws:
                self._ws = None
                self._connected_event.clear()
                # Fail any pending commands
                for future in self._pending.values():
                    if not future.done():
                        future.set_exception(
                            ConnectionError("Chrome extension disconnected.")
                        )
                self._pending.clear()

    async def run_websocket_server(self) -> None:
        """Start the WebSocket server and accept connections forever."""
        logger.info("WebSocket server listening on ws://localhost:%d", WEBSOCKET_PORT)
        async with websockets.serve(
            self._connection_handler,
            "localhost",
            WEBSOCKET_PORT,
            max_size=50 * 1024 * 1024,  # 50MB - screenshots can be large
        ):
            await asyncio.Future()  # run forever


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------
browser = BrowserConnection()
