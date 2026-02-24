// content.js - DOM automation primitives for Claude FC Browser extension
// Injected into all pages. Listens for messages from the background service worker.

(() => {
  "use strict";

  // ---------------------------------------------------------------------------
  // Message listener
  // ---------------------------------------------------------------------------
  chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
    // Respond to ping from background script (used to check injection status)
    if (message.action === "__ping") {
      sendResponse({ success: true, result: "pong" });
      return false;
    }

    // Route to the appropriate handler
    handleAction(message)
      .then((result) => sendResponse({ success: true, result }))
      .catch((err) => sendResponse({ success: false, error: err.message || String(err) }));

    // Return true to keep the message channel open for async response
    return true;
  });

  // ---------------------------------------------------------------------------
  // Action router
  // ---------------------------------------------------------------------------
  async function handleAction(message) {
    switch (message.action) {
      case "click":
        return doClick(message);
      case "type":
        return doType(message);
      case "read_page":
        return doReadPage(message);
      case "read_element":
        return doReadElement(message);
      case "scroll":
        return doScroll(message);
      case "wait_for_element":
        return doWaitForElement(message);
      case "wait_for_text":
        return doWaitForText(message);
      case "evaluate":
        return doEvaluate(message);
      case "select":
        return doSelect(message);
      case "click_at":
        return doClickAt(message);
      case "hover":
        return doHover(message);
      case "press_key":
        return doPressKey(message);
      case "click_iframe":
        return doClickIframe(message);
      case "read_iframe":
        return doReadIframe(message);
      case "find_and_click":
        return doFindAndClick(message);
      case "scrape_text":
        return doScrapeText(message);
      case "search_and_select":
        return doSearchAndSelect(message);
      default:
        throw new Error(`Unknown content script action: ${message.action}`);
    }
  }

  // ---------------------------------------------------------------------------
  // Click
  // ---------------------------------------------------------------------------
  function doClick(msg) {
    let element = null;
    let selector = msg.selector || "";
    let textSearch = msg.text || "";

    // Handle "text:..." prefix in selector
    if (selector.startsWith("text:")) {
      textSearch = selector.substring(5).trim();
      selector = "";
    }

    // First try CSS selector
    if (selector) {
      element = document.querySelector(selector);
    }

    // If no element found by selector, try finding by visible text
    if (!element && textSearch) {
      element = findElementByText(textSearch);
    }

    if (!element) {
      const target = msg.selector || textSearch || "(no selector or text provided)";
      throw new Error(`Element not found: ${target}`);
    }

    // Scroll into view if needed
    element.scrollIntoView({ behavior: "instant", block: "center" });

    // Simulate real mouse events to trigger framework event handlers
    // (React, Angular, etc. often don't respond to synthetic .click())
    const rect = element.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const eventOpts = {
      bubbles: true,
      cancelable: true,
      view: window,
      clientX: x,
      clientY: y,
    };
    element.dispatchEvent(new PointerEvent("pointerdown", eventOpts));
    element.dispatchEvent(new MouseEvent("mousedown", eventOpts));
    element.dispatchEvent(new PointerEvent("pointerup", eventOpts));
    element.dispatchEvent(new MouseEvent("mouseup", eventOpts));
    element.dispatchEvent(new MouseEvent("click", eventOpts));

    return {
      clicked: true,
      text: (element.textContent || "").trim().substring(0, 200),
      tagName: element.tagName.toLowerCase(),
    };
  }

  /**
   * Find a clickable element by its visible text content.
   * Searches buttons, links, inputs, and other interactive elements.
   */
  function findElementByText(searchText) {
    if (!searchText) return null;

    const lowerSearch = searchText.toLowerCase().trim();

    // Clickable element selectors ordered by specificity
    const clickableSelectors = [
      "button",
      "a",
      "[role='button']",
      "[role='link']",
      "[role='menuitem']",
      "[role='tab']",
      "input[type='submit']",
      "input[type='button']",
      "label",
      "[onclick]",
      "[tabindex]",
      "span",
      "div",
    ];

    for (const selector of clickableSelectors) {
      const elements = document.querySelectorAll(selector);
      for (const el of elements) {
        const elText = (el.textContent || "").trim().toLowerCase();
        // Check for exact match first
        if (elText === lowerSearch) return el;
      }
    }

    // Second pass: partial/substring match (prefer shorter matches -- more specific)
    const candidates = [];
    for (const selector of clickableSelectors) {
      const elements = document.querySelectorAll(selector);
      for (const el of elements) {
        const elText = (el.textContent || "").trim().toLowerCase();
        if (elText.includes(lowerSearch) && isVisible(el)) {
          candidates.push({ element: el, length: elText.length });
        }
      }
    }

    if (candidates.length > 0) {
      candidates.sort((a, b) => a.length - b.length);
      return candidates[0].element;
    }

    return null;
  }

  /**
   * Basic visibility check for an element.
   */
  function isVisible(el) {
    if (!el.offsetParent && el.style.position !== "fixed" && el.style.position !== "sticky") {
      return false;
    }
    const style = getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0";
  }

  // ---------------------------------------------------------------------------
  // Type
  // ---------------------------------------------------------------------------
  function doType(msg) {
    const element = document.querySelector(msg.selector);
    if (!element) throw new Error(`Element not found: ${msg.selector}`);

    // Scroll into view
    element.scrollIntoView({ behavior: "instant", block: "center" });

    // Focus the element
    element.focus();

    // Clear existing value if requested
    if (msg.clear) {
      if ("value" in element) {
        element.value = "";
      } else if (element.isContentEditable) {
        element.textContent = "";
      }
      element.dispatchEvent(new Event("input", { bubbles: true }));
      element.dispatchEvent(new Event("change", { bubbles: true }));
    }

    // Set value
    const text = msg.text || "";
    if ("value" in element) {
      // Use native input value setter to bypass React/Vue controlled component wrappers
      const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
        Object.getPrototypeOf(element),
        "value"
      );
      if (nativeInputValueSetter && nativeInputValueSetter.set) {
        nativeInputValueSetter.set.call(element, text);
      } else {
        element.value = text;
      }
    } else if (element.isContentEditable) {
      element.textContent = text;
    } else {
      throw new Error(`Element ${msg.selector} is not an input or contentEditable element`);
    }

    // Dispatch events to trigger framework handlers
    element.dispatchEvent(new Event("input", { bubbles: true }));
    element.dispatchEvent(new Event("change", { bubbles: true }));
    element.dispatchEvent(new KeyboardEvent("keyup", { bubbles: true }));

    return {
      typed: true,
      selector: msg.selector,
      length: text.length,
    };
  }

  // ---------------------------------------------------------------------------
  // Read page
  // ---------------------------------------------------------------------------
  function doReadPage(msg) {
    if (msg.format === "html") {
      return { content: document.documentElement.outerHTML };
    }
    return { content: document.body.innerText };
  }

  // ---------------------------------------------------------------------------
  // Read element
  // ---------------------------------------------------------------------------
  function doReadElement(msg) {
    const element = document.querySelector(msg.selector);
    if (!element) throw new Error(`Element not found: ${msg.selector}`);

    const rect = element.getBoundingClientRect();
    const attributes = {};
    for (const attr of element.attributes) {
      attributes[attr.name] = attr.value;
    }

    return {
      text: (element.textContent || "").trim(),
      innerHTML: element.innerHTML,
      attributes,
      boundingRect: {
        x: rect.x,
        y: rect.y,
        width: rect.width,
        height: rect.height,
        top: rect.top,
        right: rect.right,
        bottom: rect.bottom,
        left: rect.left,
      },
      tagName: element.tagName.toLowerCase(),
      isVisible: isVisible(element),
    };
  }

  // ---------------------------------------------------------------------------
  // Scroll
  // ---------------------------------------------------------------------------
  function doScroll(msg) {
    const amount = msg.amount || 500;

    // Determine the scroll target (specific element or window)
    let scrollTarget = null;
    if (msg.selector) {
      scrollTarget = document.querySelector(msg.selector);
      if (!scrollTarget) throw new Error(`Element not found: ${msg.selector}`);
    }

    // Direction-based scrolling on the target (element or window)
    if (msg.direction) {
      const target = scrollTarget || document.documentElement;
      switch (msg.direction) {
        case "up":
          target.scrollBy({ top: -amount, behavior: "smooth" });
          break;
        case "down":
          target.scrollBy({ top: amount, behavior: "smooth" });
          break;
        case "left":
          target.scrollBy({ left: -amount, behavior: "smooth" });
          break;
        case "right":
          target.scrollBy({ left: amount, behavior: "smooth" });
          break;
        case "top":
          target.scrollTo({ top: 0, behavior: "smooth" });
          break;
        case "bottom":
          target.scrollTo({ top: target.scrollHeight, behavior: "smooth" });
          break;
        default:
          throw new Error(`Unknown scroll direction: ${msg.direction}`);
      }
      return {
        scrolled: true,
        direction: msg.direction,
        amount,
        target: msg.selector || "window",
        scrollTop: target.scrollTop,
        scrollHeight: target.scrollHeight,
      };
    }

    // If only selector with no direction, scroll element into view
    if (scrollTarget && !msg.direction) {
      scrollTarget.scrollIntoView({ behavior: "smooth", block: "center" });
      return { scrolled: true, target: msg.selector, action: "scrollIntoView" };
    }

    // Pixel-based scrolling (fallback)
    const target = scrollTarget || window;
    target.scrollBy({
      left: msg.x || 0,
      top: msg.y || 0,
      behavior: "smooth",
    });

    return {
      scrolled: true,
      x: msg.x || 0,
      y: msg.y || 0,
      scrollX: window.scrollX,
      scrollY: window.scrollY,
    };
  }

  // ---------------------------------------------------------------------------
  // Wait for element
  // ---------------------------------------------------------------------------
  function doWaitForElement(msg) {
    const timeout = msg.timeout || 10000;
    const selector = msg.selector;
    const pollInterval = 250;

    return new Promise((resolve, reject) => {
      // Check immediately
      const existing = document.querySelector(selector);
      if (existing) {
        resolve({
          found: true,
          selector,
          text: (existing.textContent || "").trim().substring(0, 200),
        });
        return;
      }

      const timeoutId = setTimeout(() => {
        observer.disconnect();
        clearInterval(pollId);
        reject(new Error(`Timeout waiting for element: ${selector} (${timeout}ms)`));
      }, timeout);

      // MutationObserver for fast detection
      const observer = new MutationObserver(() => {
        const el = document.querySelector(selector);
        if (el) {
          observer.disconnect();
          clearTimeout(timeoutId);
          clearInterval(pollId);
          resolve({
            found: true,
            selector,
            text: (el.textContent || "").trim().substring(0, 200),
          });
        }
      });

      observer.observe(document.body, {
        childList: true,
        subtree: true,
        attributes: true,
      });

      // Polling fallback (MutationObserver can miss some changes)
      const pollId = setInterval(() => {
        const el = document.querySelector(selector);
        if (el) {
          observer.disconnect();
          clearTimeout(timeoutId);
          clearInterval(pollId);
          resolve({
            found: true,
            selector,
            text: (el.textContent || "").trim().substring(0, 200),
          });
        }
      }, pollInterval);
    });
  }

  // ---------------------------------------------------------------------------
  // Wait for text
  // ---------------------------------------------------------------------------
  function doWaitForText(msg) {
    const timeout = msg.timeout || 10000;
    const searchText = msg.text;
    const pollInterval = 300;

    return new Promise((resolve, reject) => {
      // Check immediately
      if (document.body.innerText.includes(searchText)) {
        resolve({ found: true, text: searchText });
        return;
      }

      const timeoutId = setTimeout(() => {
        clearInterval(pollId);
        reject(new Error(`Timeout waiting for text: "${searchText}" (${timeout}ms)`));
      }, timeout);

      const pollId = setInterval(() => {
        if (document.body.innerText.includes(searchText)) {
          clearTimeout(timeoutId);
          clearInterval(pollId);
          resolve({ found: true, text: searchText });
        }
      }, pollInterval);
    });
  }

  // ---------------------------------------------------------------------------
  // Select (dropdown)
  // ---------------------------------------------------------------------------
  function doSelect(msg) {
    const element = document.querySelector(msg.selector);
    if (!element) throw new Error(`Element not found: ${msg.selector}`);
    if (element.tagName.toLowerCase() !== "select") {
      throw new Error(`Element ${msg.selector} is not a <select> element`);
    }

    element.value = msg.value;
    element.dispatchEvent(new Event("change", { bubbles: true }));
    element.dispatchEvent(new Event("input", { bubbles: true }));

    return {
      selected: true,
      selector: msg.selector,
      value: msg.value,
    };
  }

  // ---------------------------------------------------------------------------
  // Evaluate
  // ---------------------------------------------------------------------------
  function doEvaluate(msg) {
    try {
      // Try evaluating as an expression first (e.g. "document.title")
      // Fall back to statements if that fails
      const fn = new Function(`return (async () => { return (${msg.code}); })()`);
      const resultPromise = fn();

      if (resultPromise && typeof resultPromise.then === "function") {
        return resultPromise.then((val) => ({ result: serializeValue(val) }));
      }

      return { result: serializeValue(resultPromise) };
    } catch {
      // If expression eval fails, try as statements
      try {
        const fn2 = new Function(`return (async () => { ${msg.code} })()`);
        const resultPromise2 = fn2();

        if (resultPromise2 && typeof resultPromise2.then === "function") {
          return resultPromise2.then((val) => ({ result: serializeValue(val) }));
        }

        return { result: serializeValue(resultPromise2) };
      } catch (err2) {
        throw new Error(`Evaluation error: ${err2.message}`);
      }
    }
  }

  /**
   * Safely serialize a value for JSON transport.
   */
  function serializeValue(val) {
    if (val === undefined) return null;
    if (val === null) return null;
    if (typeof val === "string" || typeof val === "number" || typeof val === "boolean") return val;
    if (val instanceof HTMLElement) {
      return {
        tagName: val.tagName.toLowerCase(),
        text: (val.textContent || "").trim().substring(0, 500),
        outerHTML: val.outerHTML.substring(0, 1000),
      };
    }
    if (val instanceof NodeList || val instanceof HTMLCollection) {
      return Array.from(val).map((el) => serializeValue(el));
    }
    try {
      return JSON.parse(JSON.stringify(val));
    } catch {
      return String(val);
    }
  }

  // ---------------------------------------------------------------------------
  // Click at coordinates
  // ---------------------------------------------------------------------------
  function doClickAt(msg) {
    const x = msg.x;
    const y = msg.y;
    const doubleClick = msg.doubleClick || false;

    const target = document.elementFromPoint(x, y) || document.body;

    const eventOpts = {
      bubbles: true,
      cancelable: true,
      view: window,
      clientX: x,
      clientY: y,
    };

    // Single click sequence
    target.dispatchEvent(new PointerEvent("pointerdown", eventOpts));
    target.dispatchEvent(new MouseEvent("mousedown", eventOpts));
    target.dispatchEvent(new PointerEvent("pointerup", eventOpts));
    target.dispatchEvent(new MouseEvent("mouseup", eventOpts));
    target.dispatchEvent(new MouseEvent("click", eventOpts));

    if (doubleClick) {
      // Second click sequence for double-click
      target.dispatchEvent(new PointerEvent("pointerdown", eventOpts));
      target.dispatchEvent(new MouseEvent("mousedown", eventOpts));
      target.dispatchEvent(new PointerEvent("pointerup", eventOpts));
      target.dispatchEvent(new MouseEvent("mouseup", eventOpts));
      target.dispatchEvent(new MouseEvent("dblclick", eventOpts));
    }

    return {
      clicked: true,
      doubleClick,
      x,
      y,
      tagName: target.tagName.toLowerCase(),
      text: (target.textContent || "").trim().substring(0, 200),
    };
  }

  // ---------------------------------------------------------------------------
  // Hover
  // ---------------------------------------------------------------------------
  function doHover(msg) {
    let element = null;
    let selector = msg.selector || "";

    // Handle "text:..." prefix
    if (selector.startsWith("text:")) {
      const textSearch = selector.substring(5).trim();
      element = findElementByText(textSearch);
    } else if (selector) {
      element = document.querySelector(selector);
    }

    if (!element) {
      throw new Error(`Element not found: ${msg.selector}`);
    }

    element.scrollIntoView({ behavior: "instant", block: "center" });

    const rect = element.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const eventOpts = {
      bubbles: true,
      cancelable: true,
      view: window,
      clientX: x,
      clientY: y,
    };

    element.dispatchEvent(new PointerEvent("pointerover", eventOpts));
    element.dispatchEvent(new MouseEvent("mouseover", eventOpts));
    element.dispatchEvent(new PointerEvent("pointerenter", { ...eventOpts, bubbles: false }));
    element.dispatchEvent(new MouseEvent("mouseenter", { ...eventOpts, bubbles: false }));
    element.dispatchEvent(new PointerEvent("pointermove", eventOpts));
    element.dispatchEvent(new MouseEvent("mousemove", eventOpts));

    return {
      hovered: true,
      selector: msg.selector,
      tagName: element.tagName.toLowerCase(),
      text: (element.textContent || "").trim().substring(0, 200),
    };
  }

  // ---------------------------------------------------------------------------
  // Press key
  // ---------------------------------------------------------------------------
  function doPressKey(msg) {
    const keyCombo = msg.key;
    let target = document.activeElement || document.body;

    // If a selector is provided, focus that element first
    if (msg.selector) {
      const el = document.querySelector(msg.selector);
      if (!el) throw new Error(`Element not found: ${msg.selector}`);
      el.focus();
      target = el;
    }

    // Parse key combo (e.g. "Control+a", "Shift+Tab", "Enter")
    const parts = keyCombo.split("+");
    const key = parts.pop();
    const modifiers = new Set(parts.map((m) => m.toLowerCase()));

    const keyEventOpts = {
      key,
      code: getKeyCode(key),
      bubbles: true,
      cancelable: true,
      view: window,
      ctrlKey: modifiers.has("control") || modifiers.has("ctrl"),
      shiftKey: modifiers.has("shift"),
      altKey: modifiers.has("alt"),
      metaKey: modifiers.has("meta") || modifiers.has("command") || modifiers.has("cmd"),
    };

    target.dispatchEvent(new KeyboardEvent("keydown", keyEventOpts));
    target.dispatchEvent(new KeyboardEvent("keypress", keyEventOpts));
    target.dispatchEvent(new KeyboardEvent("keyup", keyEventOpts));

    return {
      pressed: true,
      key: keyCombo,
      target: target.tagName.toLowerCase(),
    };
  }

  /**
   * Map common key names to their KeyboardEvent.code values.
   */
  function getKeyCode(key) {
    const codeMap = {
      Enter: "Enter",
      Tab: "Tab",
      Escape: "Escape",
      Backspace: "Backspace",
      Delete: "Delete",
      Space: "Space",
      " ": "Space",
      ArrowUp: "ArrowUp",
      ArrowDown: "ArrowDown",
      ArrowLeft: "ArrowLeft",
      ArrowRight: "ArrowRight",
      Home: "Home",
      End: "End",
      PageUp: "PageUp",
      PageDown: "PageDown",
    };
    if (codeMap[key]) return codeMap[key];
    // Single character keys
    if (key.length === 1) {
      const upper = key.toUpperCase();
      if (upper >= "A" && upper <= "Z") return `Key${upper}`;
      if (upper >= "0" && upper <= "9") return `Digit${upper}`;
    }
    return key;
  }

  // ---------------------------------------------------------------------------
  // Click inside iframe
  // ---------------------------------------------------------------------------
  async function doClickIframe(msg) {
    const iframe = document.querySelector(msg.iframeSelector);
    if (!iframe) throw new Error(`Iframe not found: ${msg.iframeSelector}`);
    if (iframe.tagName.toLowerCase() !== "iframe") {
      throw new Error(`Element ${msg.iframeSelector} is not an iframe`);
    }

    let iframeDoc;
    try {
      iframeDoc = iframe.contentDocument || iframe.contentWindow.document;
    } catch (err) {
      throw new Error(
        `Cannot access iframe content (cross-origin restriction): ${err.message}`
      );
    }

    let element = null;
    let selector = msg.selector || "";

    // Handle "text:..." prefix
    if (selector.startsWith("text:")) {
      const searchText = selector.substring(5).trim().toLowerCase();
      // Search for text within the iframe document
      const allElements = iframeDoc.querySelectorAll("button, a, [role='button'], span, div, label, [onclick], [tabindex]");
      for (const el of allElements) {
        const elText = (el.textContent || "").trim().toLowerCase();
        if (elText === searchText || elText.includes(searchText)) {
          element = el;
          break;
        }
      }
    } else if (selector) {
      element = iframeDoc.querySelector(selector);
    }

    if (!element) {
      throw new Error(`Element not found in iframe: ${msg.selector}`);
    }

    element.scrollIntoView({ behavior: "instant", block: "center" });

    const rect = element.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const eventOpts = {
      bubbles: true,
      cancelable: true,
      view: iframe.contentWindow,
      clientX: x,
      clientY: y,
    };

    element.dispatchEvent(new PointerEvent("pointerdown", eventOpts));
    element.dispatchEvent(new MouseEvent("mousedown", eventOpts));
    element.dispatchEvent(new PointerEvent("pointerup", eventOpts));
    element.dispatchEvent(new MouseEvent("mouseup", eventOpts));
    element.dispatchEvent(new MouseEvent("click", eventOpts));

    return {
      clicked: true,
      iframeSelector: msg.iframeSelector,
      selector: msg.selector,
      text: (element.textContent || "").trim().substring(0, 200),
      tagName: element.tagName.toLowerCase(),
    };
  }

  // ---------------------------------------------------------------------------
  // Read iframe content
  // ---------------------------------------------------------------------------
  function doReadIframe(msg) {
    const iframe = document.querySelector(msg.iframeSelector);
    if (!iframe) throw new Error(`Iframe not found: ${msg.iframeSelector}`);
    if (iframe.tagName.toLowerCase() !== "iframe") {
      throw new Error(`Element ${msg.iframeSelector} is not an iframe`);
    }

    let iframeDoc;
    try {
      iframeDoc = iframe.contentDocument || iframe.contentWindow.document;
    } catch (err) {
      throw new Error(
        `Cannot access iframe content (cross-origin restriction): ${err.message}`
      );
    }

    const format = msg.format || "text";
    if (format === "html") {
      return { content: iframeDoc.documentElement.outerHTML };
    }
    return { content: iframeDoc.body.innerText };
  }

  // ---------------------------------------------------------------------------
  // Find and click: click the first element whose text contains ALL given strings
  // ---------------------------------------------------------------------------
  function doFindAndClick(msg) {
    const texts = msg.texts || [];
    if (texts.length === 0) throw new Error("No texts provided for find_and_click");

    const containerSelector = msg.containerSelector || null;
    const container = containerSelector
      ? document.querySelector(containerSelector)
      : document;
    if (!container) throw new Error(`Container not found: ${containerSelector}`);

    // Search all elements within the container
    const selectors = msg.elementSelectors || "a, button, div, span, li, [role='option'], [role='menuitem']";
    const elements = container.querySelectorAll(selectors);

    const lowerTexts = texts.map((t) => t.toLowerCase().trim());

    // Find first element containing ALL text patterns
    for (const el of elements) {
      const elText = (el.textContent || "").toLowerCase();
      if (lowerTexts.every((t) => elText.includes(t))) {
        el.scrollIntoView({ behavior: "instant", block: "center" });

        const rect = el.getBoundingClientRect();
        const x = rect.left + rect.width / 2;
        const y = rect.top + rect.height / 2;
        const eventOpts = {
          bubbles: true,
          cancelable: true,
          view: window,
          clientX: x,
          clientY: y,
        };
        el.dispatchEvent(new PointerEvent("pointerdown", eventOpts));
        el.dispatchEvent(new MouseEvent("mousedown", eventOpts));
        el.dispatchEvent(new PointerEvent("pointerup", eventOpts));
        el.dispatchEvent(new MouseEvent("mouseup", eventOpts));
        el.dispatchEvent(new MouseEvent("click", eventOpts));

        return {
          found: true,
          clicked: (el.textContent || "").trim().substring(0, 200),
          tagName: el.tagName.toLowerCase(),
          href: el.href || null,
        };
      }
    }

    // Not found — return available items for debugging
    const available = Array.from(elements)
      .map((el) => (el.textContent || "").trim())
      .filter((t) => t.length > 0 && t.length < 200)
      .slice(0, 15);

    // Also check if there are any elements at all that contain the search texts
    const allPageElements = document.querySelectorAll("*");
    const matchingAnywhere = [];
    for (const el of allPageElements) {
      const t = (el.textContent || "").trim();
      if (t.length > 0 && t.length < 200 && lowerTexts.some((lt) => t.toLowerCase().includes(lt))) {
        matchingAnywhere.push({
          tag: el.tagName.toLowerCase(),
          class: el.className ? String(el.className).substring(0, 100) : "",
          text: t.substring(0, 150),
        });
        if (matchingAnywhere.length >= 10) break;
      }
    }

    return {
      found: false,
      searchedFor: texts,
      totalElements: elements.length,
      availableItems: available,
      matchingAnywhere,
    };
  }

  // ---------------------------------------------------------------------------
  // Scrape text: try multiple CSS selectors and return the first match
  // ---------------------------------------------------------------------------
  function doScrapeText(msg) {
    const selectors = msg.selectors || [];
    const results = {};

    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) {
        results[sel] = (el.textContent || "").trim();
      }
    }

    // Also support a regex pattern against the full page text
    if (msg.pattern) {
      try {
        const regex = new RegExp(msg.pattern, msg.patternFlags || "i");
        const match = document.body.innerText.match(regex);
        if (match) {
          results.__pattern_match = match[0];
          if (match[1]) results.__pattern_group1 = match[1];
        }
      } catch (e) {
        results.__pattern_error = e.message;
      }
    }

    return results;
  }

  // ---------------------------------------------------------------------------
  // Search and select: type into a search input, wait for dropdown, click match
  // All done in one action so the dropdown doesn't disappear between commands
  // ---------------------------------------------------------------------------
  async function doSearchAndSelect(msg) {
    const inputSelector = msg.inputSelector;
    const searchText = msg.searchText;
    const matchTexts = msg.matchTexts || [];
    const timeout = msg.timeout || 5000;

    // 1. Find and focus the search input
    const input = document.querySelector(inputSelector);
    if (!input) throw new Error(`Search input not found: ${inputSelector}`);

    input.scrollIntoView({ behavior: "instant", block: "center" });
    input.focus();
    input.click();

    // 2. Clear and type the search text
    // Use native setter to work with React/frameworks
    const nativeSetter = Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(input), "value"
    );
    if (nativeSetter && nativeSetter.set) {
      nativeSetter.set.call(input, "");
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }

    // Type character by character to trigger autocomplete
    for (const char of searchText) {
      if (nativeSetter && nativeSetter.set) {
        nativeSetter.set.call(input, input.value + char);
      } else {
        input.value += char;
      }
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new KeyboardEvent("keydown", { key: char, bubbles: true }));
      input.dispatchEvent(new KeyboardEvent("keyup", { key: char, bubbles: true }));
      // Small delay between characters
      await new Promise((r) => setTimeout(r, 50));
    }

    // 3. Poll for dropdown items matching our criteria
    const lowerMatchTexts = matchTexts.map((t) => t.toLowerCase().trim());
    const startTime = Date.now();
    const pollInterval = 200;

    while (Date.now() - startTime < timeout) {
      await new Promise((r) => setTimeout(r, pollInterval));

      // Search ALL elements on the page for ones matching our texts
      // Use broad selectors to catch any dropdown implementation
      const candidates = document.querySelectorAll(
        "a, li, div, span, td, option, [role='option'], [role='listbox'] *, .dropdown *, [class*='suggest'] *, [class*='autocomp'] *, [class*='search'] *"
      );

      // Collect ALL matching elements, then pick the smallest (most specific)
      const matches = [];
      for (const el of candidates) {
        // Skip the input itself
        if (el === input) continue;
        const text = (el.textContent || "").trim();
        if (text.length === 0 || text.length > 300) continue;

        // Check if this element contains ALL match texts
        const lowerText = text.toLowerCase();
        if (lowerMatchTexts.every((t) => lowerText.includes(t))) {
          matches.push({ el, textLen: text.length });
        }
      }

      if (matches.length > 0) {
        // Pick the smallest (shortest text = most specific element)
        matches.sort((a, b) => a.textLen - b.textLen);
        const best = matches[0].el;
        const bestText = (best.textContent || "").trim();

        best.scrollIntoView({ behavior: "instant", block: "center" });
        const rect = best.getBoundingClientRect();
        const x = rect.left + rect.width / 2;
        const y = rect.top + rect.height / 2;
        const eventOpts = {
          bubbles: true, cancelable: true, view: window,
          clientX: x, clientY: y,
        };
        best.dispatchEvent(new PointerEvent("pointerdown", eventOpts));
        best.dispatchEvent(new MouseEvent("mousedown", eventOpts));
        best.dispatchEvent(new PointerEvent("pointerup", eventOpts));
        best.dispatchEvent(new MouseEvent("mouseup", eventOpts));
        best.dispatchEvent(new MouseEvent("click", eventOpts));

        return {
          found: true,
          clicked: bestText.substring(0, 200),
          tagName: best.tagName.toLowerCase(),
          className: best.className ? String(best.className).substring(0, 100) : "",
          href: best.href || null,
          matchCount: matches.length,
        };
      }
    }

    // Timeout — gather debug info about what IS on the page
    const allElements = document.querySelectorAll("a, li, div, span");
    const debugItems = [];
    for (const el of allElements) {
      const t = (el.textContent || "").trim();
      if (t.length > 3 && t.length < 200) {
        const lt = t.toLowerCase();
        if (lowerMatchTexts.some((mt) => lt.includes(mt))) {
          debugItems.push({
            tag: el.tagName.toLowerCase(),
            class: el.className ? String(el.className).substring(0, 80) : "",
            text: t.substring(0, 150),
          });
          if (debugItems.length >= 10) break;
        }
      }
    }

    return {
      found: false,
      searchedFor: matchTexts,
      inputValue: input.value,
      debugItems,
    };
  }
})();
