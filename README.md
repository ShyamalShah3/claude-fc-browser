# Claude FC Browser

*Created by [Shyamal Shah](https://github.com/ShyamalShah3)*

Chrome extension + MCP server for automating EA FC Ultimate Team through Claude Code. Manages transfer lists, looks up player prices on FUTBIN in parallel, and batch-lists players for sale — all through your real browser.

## Architecture

```
Claude Code CLI
    ↕ (stdio — MCP protocol)
Python MCP Server (localhost)
    ↕ (WebSocket on ws://localhost:7865)
Chrome Extension (background service worker)
    ↕ (chrome.tabs / chrome.scripting APIs)
Web Pages (EA Web App, FUTBIN, etc.)
```

## Prerequisites

- **Python 3.10+** with `pip`
- **Google Chrome**
- **Claude Code** CLI

## Setup

### 1. Install Python dependencies

```bash
cd server
pip install -e .
```

This installs the `mcp` SDK and `websockets` library.

### 2. Load the Chrome extension

The extension is not published on the Chrome Web Store, so you need to load it manually as an unpacked extension:

1. Open Chrome and navigate to `chrome://extensions`
2. Enable **Developer mode** using the toggle in the top-right corner
3. Click **Load unpacked** in the top-left
4. Select the `extension/` directory from this repo
5. The Claude FC Browser icon should appear in your toolbar with a red "OFF" badge

To verify it loaded correctly, click the extension icon — you should see a dark popup showing "Disconnected" and the WebSocket URL `ws://localhost:7865`.

**Updating the extension:** After pulling new changes, go to `chrome://extensions` and click the refresh icon on the Claude FC Browser card to reload the updated code.

**Pinning the extension:** Click the puzzle piece icon in Chrome's toolbar and pin Claude FC Browser so the badge (ON/OFF/Paused) is always visible.

### 3. Configure Claude Code

Add the MCP server to your Claude Code config. Copy the snippet below into your project's `.mcp.json` or `~/.claude.json`, replacing `<path-to-repo>` with the actual path:

```json
{
  "mcpServers": {
    "claude-fc-browser": {
      "command": "python3",
      "args": ["-m", "claude_fc"],
      "cwd": "<path-to-repo>/claude-fc-browser/server/src",
      "env": {
        "PYTHONPATH": "<path-to-repo>/claude-fc-browser/server/src"
      }
    }
  }
}
```

### 4. Verify the connection

1. Start Claude Code in a project that has the MCP config
2. The extension badge should turn green ("ON") indicating the WebSocket connection is active
3. Try a basic command: ask Claude to navigate to a URL

## Usage

Once connected, Claude Code can use the browser tools naturally in conversation. For example:

- "Go to the EA Web App and read my transfer list"
- "Look up the price of Mbappé on FUTBIN"
- "List Kubo for 700/750 coins"
- "Look up prices for these 5 players and list them all"

### Manual Takeover

Click the extension icon to **pause automation** when you need to interact with the browser manually (e.g., logging in, solving CAPTCHAs). Click **Resume** when done. Claude Code will wait and resume where it left off.

## Tools Reference

### Browser Navigation

| Tool | Description |
|------|-------------|
| `browser_navigate` | Navigate the active tab to a URL |
| `browser_new_tab` | Open a new tab, optionally with a URL |
| `browser_close_tab` | Close a tab by ID (or the active tab) |
| `browser_search` | Google search in a new tab |
| `browser_get_url` | Get the current tab's URL |
| `browser_get_tabs` | List all open tabs |
| `browser_switch_tab` | Switch to a tab by ID |

### Browser Interaction

| Tool | Description |
|------|-------------|
| `browser_click` | Click an element by CSS selector or `text:` match |
| `browser_click_at` | Click at x,y coordinates (with optional double-click) |
| `browser_type` | Type text into an input field |
| `browser_press_key` | Press a key or key combination (e.g., `Enter`, `Control+a`) |
| `browser_scroll` | Scroll the page or a specific element |
| `browser_select` | Select an option from a dropdown |
| `browser_hover` | Hover over an element |

### Browser Reading

| Tool | Description |
|------|-------------|
| `browser_read_page` | Read page content as text or HTML |
| `browser_read_element` | Read an element's text, attributes, and bounding rect |
| `browser_screenshot` | Capture a JPEG screenshot (inline or saved to file) |
| `browser_clear_screenshots` | Delete saved screenshot files from disk |

### iFrame Support

| Tool | Description |
|------|-------------|
| `browser_click_iframe` | Click an element inside an iframe |
| `browser_read_iframe` | Read text or HTML from an iframe |

### Waiting

| Tool | Description |
|------|-------------|
| `browser_wait_for_element` | Wait for an element to appear (CSS selector) |
| `browser_wait_for_text` | Wait for specific text to appear on the page |

### Automation Control

| Tool | Description |
|------|-------------|
| `browser_status` | Check connection and pause state |
| `browser_pause` | Pause automation for manual browser use |
| `browser_resume` | Resume automation |
| `browser_wait_for_user` | Show a message and wait for the user to click Resume |
| `browser_evaluate` | Execute JavaScript in the page context |

### EA FC Transfer Market

| Tool | Description |
|------|-------------|
| `fc_read_transfer_list` | Read the transfer list page text (player names, ratings, status) |
| `fc_list_player` | List a single player for sale (click, set prices, confirm) |
| `fc_list_players_batch` | List multiple players for sale in sequence |

### FUTBIN Price Lookup

| Tool | Description |
|------|-------------|
| `fc_lookup_price` | Look up a single player's price (navigates to FUTBIN, returns screenshot) |
| `fc_lookup_prices` | Look up multiple players in parallel (opens tabs concurrently, reads page text) |

### EasySBC

| Tool | Description |
|------|-------------|
| `fc_get_sbc_solution` | Look up the cheapest SBC solution on easysbc.io |

## Project Structure

```
claude-fc-browser/
├── extension/                  # Chrome Extension (Manifest V3)
│   ├── manifest.json
│   ├── background.js           # Service worker — WebSocket client + command router
│   ├── content.js              # Content script — DOM interaction primitives
│   ├── popup.html              # Status popup with pause/resume toggle
│   ├── popup.js
│   └── icons/
├── server/                     # Python MCP Server
│   ├── pyproject.toml
│   └── src/claude_fc/
│       ├── server.py           # MCP + WebSocket server entry point
│       ├── browser.py          # WebSocket connection manager
│       ├── tools/              # Core browser tool modules
│       │   ├── navigation.py   # navigate, tabs, search
│       │   ├── interaction.py  # click, type, scroll, hover, keys
│       │   ├── reading.py      # read page, screenshot
│       │   ├── waiting.py      # wait for element/text
│       │   └── control.py      # pause, resume, status, evaluate
│       ├── domains/            # High-level automation tools
│       │   ├── ea_webapp.py    # Transfer list, player listing
│       │   ├── futbin.py       # Price lookups (single + parallel)
│       │   └── easysbc.py      # SBC solutions
│       └── state/              # Persistent local state
│           ├── inventory.py    # Club player inventory
│           └── prices.py       # FUTBIN price cache (15-min TTL)
├── claude-config.json          # Example MCP config for Claude Code
└── .gitignore
```

## How It Works

### WebSocket Protocol

The extension connects to the MCP server via WebSocket on `ws://localhost:7865`. Commands use a request-response pattern:

```json
// Server → Extension
{"id": "uuid", "action": "click", "params": {"selector": ".buy-btn"}}

// Extension → Server (success)
{"id": "uuid", "success": true, "result": {"clicked": true}}

// Extension → Server (error)
{"id": "uuid", "success": false, "error": "Element not found"}
```

### Screenshots

Screenshots are captured as JPEG (quality 80 by default) to keep context usage low. A single screenshot is typically 500KB-1MB, compared to 5-10MB for PNG. The quality parameter is configurable (1-100).

### Parallel Price Lookups

`fc_lookup_prices` opens multiple FUTBIN tabs simultaneously using `batch_open_tabs`. All pages load concurrently in the browser. Page text is then read from each tab via content scripts running on background tabs — no tab switching required. This makes batch lookups significantly faster than sequential ones.

### Click Event Dispatch

The extension dispatches full mouse event sequences (`pointerdown` → `mousedown` → `pointerup` → `mouseup` → `click`) to ensure compatibility with framework event handlers (React, Angular, etc.) that don't respond to synthetic `.click()` calls.

## License

Apache 2.0
