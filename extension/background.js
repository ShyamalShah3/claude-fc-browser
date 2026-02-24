// background.js - Service worker for Claude FC Browser extension
// Connects to Python MCP server via WebSocket and dispatches browser automation commands.

(() => {
  "use strict";

  // ---------------------------------------------------------------------------
  // Configuration
  // ---------------------------------------------------------------------------
  const WS_URL = "ws://localhost:7865";
  const PING_INTERVAL_MS = 25_000;
  const RECONNECT_BASE_MS = 1_000;
  const RECONNECT_MAX_MS = 30_000;

  // ---------------------------------------------------------------------------
  // State
  // ---------------------------------------------------------------------------
  let ws = null;
  let reconnectDelay = RECONNECT_BASE_MS;
  let reconnectTimer = null;
  let pingTimer = null;
  let paused = false;
  let waitForUserMessage = null;
  let waitForUserResolve = null;

  // ---------------------------------------------------------------------------
  // Badge helpers
  // ---------------------------------------------------------------------------
  function setBadge(text, color) {
    chrome.action.setBadgeText({ text });
    chrome.action.setBadgeBackgroundColor({ color });
  }

  function updateBadge() {
    if (paused) {
      setBadge("||", "#F59E0B"); // yellow
    } else if (ws && ws.readyState === WebSocket.OPEN) {
      setBadge("ON", "#22C55E"); // green
    } else {
      setBadge("OFF", "#EF4444"); // red
    }
  }

  // ---------------------------------------------------------------------------
  // WebSocket connection management
  // ---------------------------------------------------------------------------
  function connect() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return;
    }

    try {
      ws = new WebSocket(WS_URL);
    } catch (err) {
      console.error("[Claude FC] WebSocket constructor error:", err);
      scheduleReconnect();
      return;
    }

    ws.onopen = () => {
      console.log("[Claude FC] WebSocket connected");
      reconnectDelay = RECONNECT_BASE_MS;
      updateBadge();
      startPing();
      sendStatusEvent();
    };

    ws.onclose = (event) => {
      console.log("[Claude FC] WebSocket closed:", event.code, event.reason);
      cleanup();
      updateBadge();
      scheduleReconnect();
    };

    ws.onerror = (err) => {
      console.error("[Claude FC] WebSocket error:", err);
      // onclose will fire after this, triggering reconnect
    };

    ws.onmessage = (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch (err) {
        console.error("[Claude FC] Invalid JSON from server:", err);
        return;
      }
      handleCommand(msg);
    };
  }

  function cleanup() {
    if (pingTimer) {
      clearInterval(pingTimer);
      pingTimer = null;
    }
    ws = null;
  }

  function scheduleReconnect() {
    if (reconnectTimer) return;
    console.log(`[Claude FC] Reconnecting in ${reconnectDelay}ms...`);
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      reconnectDelay = Math.min(reconnectDelay * 2, RECONNECT_MAX_MS);
      connect();
    }, reconnectDelay);
  }

  function startPing() {
    if (pingTimer) clearInterval(pingTimer);
    pingTimer = setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "ping" }));
      }
    }, PING_INTERVAL_MS);
  }

  // ---------------------------------------------------------------------------
  // Send helpers
  // ---------------------------------------------------------------------------
  function wsSend(data) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(data));
    }
  }

  function sendResponse(id, success, resultOrError) {
    const payload = { id, success };
    if (success) {
      payload.result = resultOrError;
    } else {
      payload.error = typeof resultOrError === "string" ? resultOrError : String(resultOrError);
    }
    wsSend(payload);
  }

  async function sendStatusEvent() {
    const tab = await getActiveTab();
    wsSend({
      type: "status",
      paused,
      activeTab: tab ? { id: tab.id, url: tab.url } : null,
    });
  }

  // ---------------------------------------------------------------------------
  // Utility: get active tab
  // ---------------------------------------------------------------------------
  async function getActiveTab() {
    try {
      const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
      return tabs.length > 0 ? tabs[0] : null;
    } catch {
      return null;
    }
  }

  async function resolveTabId(params) {
    if (params && params.tabId) return params.tabId;
    const tab = await getActiveTab();
    if (!tab) throw new Error("No active tab found");
    return tab.id;
  }

  /**
   * Wait for a tab to finish loading (status === "complete").
   * Resolves when the tab is loaded, or rejects on timeout.
   */
  function waitForTabLoad(tabId, timeoutMs = 30000) {
    return new Promise((resolve, reject) => {
      const timeoutId = setTimeout(() => {
        chrome.tabs.onUpdated.removeListener(listener);
        // Resolve anyway — the page may be usable even if not "complete"
        resolve();
      }, timeoutMs);

      function listener(updatedTabId, changeInfo) {
        if (updatedTabId === tabId && changeInfo.status === "complete") {
          chrome.tabs.onUpdated.removeListener(listener);
          clearTimeout(timeoutId);
          resolve();
        }
      }

      // Check if already loaded
      chrome.tabs.get(tabId).then((tab) => {
        if (tab.status === "complete") {
          clearTimeout(timeoutId);
          resolve();
        } else {
          chrome.tabs.onUpdated.addListener(listener);
        }
      }).catch(() => {
        clearTimeout(timeoutId);
        reject(new Error(`Tab ${tabId} not found`));
      });
    });
  }

  // ---------------------------------------------------------------------------
  // Ensure content script is injected
  // ---------------------------------------------------------------------------
  async function ensureContentScript(tabId) {
    try {
      // Try sending a ping; if the content script is there it will respond.
      await chrome.tabs.sendMessage(tabId, { action: "__ping" });
    } catch {
      // Content script not loaded -- inject it manually.
      try {
        await chrome.scripting.executeScript({
          target: { tabId },
          files: ["content.js"],
        });
      } catch (injectErr) {
        throw new Error(`Cannot inject content script into tab ${tabId}: ${injectErr.message}`);
      }
    }
  }

  // ---------------------------------------------------------------------------
  // Send a command to the content script and await a response
  // ---------------------------------------------------------------------------
  async function sendToContentScript(tabId, message) {
    await ensureContentScript(tabId);
    return new Promise((resolve, reject) => {
      chrome.tabs.sendMessage(tabId, message, (response) => {
        if (chrome.runtime.lastError) {
          reject(new Error(chrome.runtime.lastError.message));
          return;
        }
        if (!response) {
          reject(new Error("No response from content script"));
          return;
        }
        if (response.success) {
          resolve(response.result);
        } else {
          reject(new Error(response.error || "Unknown content script error"));
        }
      });
    });
  }

  // ---------------------------------------------------------------------------
  // Command dispatcher
  // ---------------------------------------------------------------------------
  const UNPAUSED_ONLY_BYPASS = new Set(["get_status", "resume"]);

  async function handleCommand(msg) {
    const { id, action, params } = msg;
    if (!id || !action) {
      console.warn("[Claude FC] Malformed command:", msg);
      return;
    }

    // Pause gate
    if (paused && !UNPAUSED_ONLY_BYPASS.has(action)) {
      sendResponse(id, false, "Automation is paused. Send 'resume' to continue.");
      return;
    }

    try {
      const result = await executeAction(action, params || {});
      sendResponse(id, true, result);
    } catch (err) {
      sendResponse(id, false, err.message || String(err));
    }
  }

  async function executeAction(action, params) {
    switch (action) {
      // ---- Navigation ----
      case "navigate": {
        if (!params.url) throw new Error("Missing 'url' parameter");
        const tab = await getActiveTab();
        if (!tab) throw new Error("No active tab found");
        await chrome.tabs.update(tab.id, { url: params.url });
        // Wait for the page to finish loading
        await waitForTabLoad(tab.id);
        return { tabId: tab.id, url: params.url };
      }

      // ---- New tab ----
      case "new_tab": {
        const createOpts = { active: true };
        if (params.url) createOpts.url = params.url;
        const newTab = await chrome.tabs.create(createOpts);
        if (params.url) {
          await waitForTabLoad(newTab.id, 15000);
        }
        return { tabId: newTab.id, url: params.url || "chrome://newtab" };
      }

      // ---- Close tab ----
      case "close_tab": {
        let tabId = params.tabId;
        if (!tabId) {
          const tab = await getActiveTab();
          if (!tab) throw new Error("No active tab found");
          tabId = tab.id;
        }
        await chrome.tabs.remove(tabId);
        return { closed: true, tabId };
      }

      // ---- Click ----
      case "click": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "click",
          selector: params.selector,
          text: params.text,
        });
      }

      // ---- Type ----
      case "type": {
        const tabId = await resolveTabId(params);
        if (!params.selector) throw new Error("Missing 'selector' parameter");
        if (params.text === undefined && params.value === undefined) {
          throw new Error("Missing 'text' or 'value' parameter");
        }
        return await sendToContentScript(tabId, {
          action: "type",
          selector: params.selector,
          text: params.text !== undefined ? params.text : params.value,
          clear: params.clear !== undefined ? params.clear : true,
        });
      }

      // ---- Read page ----
      case "read_page": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "read_page",
          format: params.format || "text",
        });
      }

      // ---- Read element ----
      case "read_element": {
        const tabId = await resolveTabId(params);
        if (!params.selector) throw new Error("Missing 'selector' parameter");
        return await sendToContentScript(tabId, {
          action: "read_element",
          selector: params.selector,
        });
      }

      // ---- Screenshot ----
      case "screenshot": {
        try {
          const tab = await getActiveTab();
          if (!tab) throw new Error("No active tab found");
          // Ensure the tab is fully loaded before capturing
          if (tab.status !== "complete") {
            await waitForTabLoad(tab.id, 10000);
          }
          const quality = params.quality || 80;
          const dataUrl = await chrome.tabs.captureVisibleTab(tab.windowId, {
            format: "jpeg",
            quality,
          });
          // Strip the data URL prefix
          const base64 = dataUrl.replace(/^data:image\/\w+;base64,/, "");
          return { image: base64, format: "jpeg", tabId: tab.id, url: tab.url };
        } catch (err) {
          throw new Error(
            `Screenshot failed: ${err.message}. ` +
            "Make sure the active tab is a regular web page (not chrome:// or extension pages)."
          );
        }
      }

      // ---- Scroll ----
      case "scroll": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "scroll",
          direction: params.direction || null,
          amount: params.amount || 500,
          selector: params.selector || null,
          x: params.x || 0,
          y: params.y || 0,
        });
      }

      // ---- Wait for element ----
      case "wait_for_element": {
        const tabId = await resolveTabId(params);
        if (!params.selector) throw new Error("Missing 'selector' parameter");
        return await sendToContentScript(tabId, {
          action: "wait_for_element",
          selector: params.selector,
          timeout: params.timeout || 10000,
        });
      }

      // ---- Wait for text ----
      case "wait_for_text": {
        const tabId = await resolveTabId(params);
        if (!params.text) throw new Error("Missing 'text' parameter");
        return await sendToContentScript(tabId, {
          action: "wait_for_text",
          text: params.text,
          timeout: params.timeout || 10000,
        });
      }

      // ---- Evaluate ----
      case "evaluate": {
        const tabId = await resolveTabId(params);
        if (!params.code) throw new Error("Missing 'code' parameter");
        return await sendToContentScript(tabId, {
          action: "evaluate",
          code: params.code,
        });
      }

      // ---- Select (dropdown) ----
      case "select": {
        const tabId = await resolveTabId(params);
        if (!params.selector) throw new Error("Missing 'selector' parameter");
        if (!params.value) throw new Error("Missing 'value' parameter");
        return await sendToContentScript(tabId, {
          action: "select",
          selector: params.selector,
          value: params.value,
        });
      }

      // ---- Tab management ----
      case "get_tabs": {
        const tabs = await chrome.tabs.query({});
        return tabs.map((t) => ({
          id: t.id,
          url: t.url,
          title: t.title,
          active: t.active,
          windowId: t.windowId,
        }));
      }

      case "switch_tab": {
        if (!params.tabId) throw new Error("Missing 'tabId' parameter");
        await chrome.tabs.update(params.tabId, { active: true });
        const tab = await chrome.tabs.get(params.tabId);
        if (tab.windowId) {
          await chrome.windows.update(tab.windowId, { focused: true });
        }
        return { tabId: tab.id, url: tab.url, title: tab.title };
      }

      case "get_url": {
        const tab = await getActiveTab();
        if (!tab) throw new Error("No active tab found");
        return { url: tab.url, title: tab.title, tabId: tab.id };
      }

      // ---- Pause / Resume ----
      case "pause": {
        paused = true;
        updateBadge();
        sendStatusEvent();
        return { paused: true };
      }

      case "resume": {
        paused = false;
        waitForUserMessage = null;
        if (waitForUserResolve) {
          waitForUserResolve();
          waitForUserResolve = null;
        }
        updateBadge();
        sendStatusEvent();
        return { paused: false };
      }

      case "get_status": {
        const activeTab = await getActiveTab();
        return {
          connected: ws !== null && ws.readyState === WebSocket.OPEN,
          paused,
          waitForUserMessage,
          activeTab: activeTab
            ? { id: activeTab.id, url: activeTab.url, title: activeTab.title }
            : null,
        };
      }

      case "wait_for_user": {
        waitForUserMessage = params.message || "Action required. Click Resume when ready.";
        paused = true;
        updateBadge();
        sendStatusEvent();
        return new Promise((resolve) => {
          waitForUserResolve = () => resolve({ resumed: true });
        });
      }

      // ---- Click at coordinates ----
      case "click_at": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "click_at",
          x: params.x,
          y: params.y,
          doubleClick: params.doubleClick || false,
        });
      }

      // ---- Hover ----
      case "hover": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "hover",
          selector: params.selector,
        });
      }

      // ---- Press key ----
      case "press_key": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "press_key",
          key: params.key,
          selector: params.selector || null,
        });
      }

      // ---- Click inside iframe ----
      case "click_iframe": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "click_iframe",
          iframeSelector: params.iframeSelector,
          selector: params.selector,
        });
      }

      // ---- Read iframe content ----
      case "read_iframe": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "read_iframe",
          iframeSelector: params.iframeSelector,
          format: params.format || "text",
        });
      }

      // ---- Find and click by multiple text patterns ----
      case "find_and_click": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "find_and_click",
          texts: params.texts,
          containerSelector: params.containerSelector || null,
          elementSelectors: params.elementSelectors || null,
        });
      }

      // ---- Scrape text from page using selectors ----
      case "scrape_text": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "scrape_text",
          selectors: params.selectors || [],
          pattern: params.pattern || null,
          patternFlags: params.patternFlags || null,
        });
      }

      // ---- Search input and select from dropdown (all in one) ----
      case "search_and_select": {
        const tabId = await resolveTabId(params);
        return await sendToContentScript(tabId, {
          action: "search_and_select",
          inputSelector: params.inputSelector,
          searchText: params.searchText,
          matchTexts: params.matchTexts || [],
          timeout: params.timeout || 5000,
        });
      }

      // ---- Batch open tabs (load concurrently) ----
      case "batch_open_tabs": {
        if (!params.urls || !Array.isArray(params.urls)) {
          throw new Error("Missing 'urls' array parameter");
        }
        // Create all tabs
        const tabPromises = params.urls.map((url) =>
          chrome.tabs.create({ url, active: false })
        );
        const tabs = await Promise.all(tabPromises);

        // Wait for all tabs to load concurrently
        const loadPromises = tabs.map((tab) => waitForTabLoad(tab.id, 15000));
        await Promise.all(loadPromises);

        return {
          tabs: tabs.map((tab) => ({
            tabId: tab.id,
            url: tab.url || tab.pendingUrl,
          })),
        };
      }

      default:
        throw new Error(`Unknown action: ${action}`);
    }
  }

  // ---------------------------------------------------------------------------
  // Message handler for popup and other extension pages
  // ---------------------------------------------------------------------------
  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    if (message.target !== "background") return false;

    (async () => {
      try {
        switch (message.action) {
          case "get_status": {
            const activeTab = await getActiveTab();
            sendResponse({
              success: true,
              result: {
                connected: ws !== null && ws.readyState === WebSocket.OPEN,
                paused,
                waitForUserMessage,
                activeTab: activeTab
                  ? { id: activeTab.id, url: activeTab.url, title: activeTab.title }
                  : null,
              },
            });
            break;
          }

          case "pause": {
            paused = true;
            updateBadge();
            sendStatusEvent();
            sendResponse({ success: true, result: { paused: true } });
            break;
          }

          case "resume": {
            paused = false;
            waitForUserMessage = null;
            if (waitForUserResolve) {
              waitForUserResolve();
              waitForUserResolve = null;
            }
            updateBadge();
            sendStatusEvent();
            sendResponse({ success: true, result: { paused: false } });
            break;
          }

          default:
            sendResponse({ success: false, error: `Unknown action: ${message.action}` });
        }
      } catch (err) {
        sendResponse({ success: false, error: err.message });
      }
    })();

    // Return true to keep the message channel open for async sendResponse
    return true;
  });

  // ---------------------------------------------------------------------------
  // Initialization
  // ---------------------------------------------------------------------------
  updateBadge();
  connect();
})();
