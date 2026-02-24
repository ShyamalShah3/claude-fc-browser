// popup.js - Popup UI controller for Claude FC Browser extension

(() => {
  "use strict";

  const statusDot = document.getElementById("statusDot");
  const statusText = document.getElementById("statusText");
  const tabInfo = document.getElementById("tabInfo");
  const userMessage = document.getElementById("userMessage");
  const toggleBtn = document.getElementById("toggleBtn");

  let currentState = {
    connected: false,
    paused: false,
    waitForUserMessage: null,
    activeTab: null,
  };

  // ---------------------------------------------------------------------------
  // Fetch status from background
  // ---------------------------------------------------------------------------
  function fetchStatus() {
    chrome.runtime.sendMessage(
      { target: "background", action: "get_status" },
      (response) => {
        if (chrome.runtime.lastError) {
          updateUI({ connected: false, paused: false, waitForUserMessage: null, activeTab: null });
          return;
        }
        if (response && response.success) {
          currentState = response.result;
          updateUI(currentState);
        }
      }
    );
  }

  // ---------------------------------------------------------------------------
  // Update the popup UI
  // ---------------------------------------------------------------------------
  function updateUI(state) {
    // Status dot and text
    if (!state.connected) {
      statusDot.className = "status-dot disconnected";
      statusText.textContent = "Disconnected";
    } else if (state.paused) {
      statusDot.className = "status-dot paused";
      statusText.textContent = "Paused";
    } else {
      statusDot.className = "status-dot connected";
      statusText.textContent = "Connected";
    }

    // Active tab info
    if (state.activeTab && state.activeTab.url) {
      tabInfo.innerHTML = "Active: <span>" + escapeHtml(truncate(state.activeTab.url, 45)) + "</span>";
    } else {
      tabInfo.textContent = "";
    }

    // User message (from wait_for_user)
    if (state.paused && state.waitForUserMessage) {
      userMessage.textContent = state.waitForUserMessage;
      userMessage.classList.add("visible");
    } else {
      userMessage.classList.remove("visible");
    }

    // Toggle button
    if (!state.connected) {
      toggleBtn.disabled = true;
      toggleBtn.textContent = "Pause Automation";
      toggleBtn.className = "pause-btn";
    } else if (state.paused) {
      toggleBtn.disabled = false;
      toggleBtn.textContent = "Resume Automation";
      toggleBtn.className = "resume-btn";
    } else {
      toggleBtn.disabled = false;
      toggleBtn.textContent = "Pause Automation";
      toggleBtn.className = "pause-btn";
    }
  }

  // ---------------------------------------------------------------------------
  // Button click handler
  // ---------------------------------------------------------------------------
  toggleBtn.addEventListener("click", () => {
    const action = currentState.paused ? "resume" : "pause";
    toggleBtn.disabled = true;

    chrome.runtime.sendMessage(
      { target: "background", action },
      (response) => {
        if (chrome.runtime.lastError) {
          console.error("Error sending message:", chrome.runtime.lastError);
          toggleBtn.disabled = false;
          return;
        }
        // Refresh status
        fetchStatus();
      }
    );
  });

  // ---------------------------------------------------------------------------
  // Helpers
  // ---------------------------------------------------------------------------
  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  function truncate(str, maxLen) {
    if (!str) return "";
    if (str.length <= maxLen) return str;
    return str.substring(0, maxLen - 3) + "...";
  }

  // ---------------------------------------------------------------------------
  // Init: fetch status immediately and poll every second
  // ---------------------------------------------------------------------------
  fetchStatus();
  setInterval(fetchStatus, 1000);
})();
