(function initGroundControlShortcuts() {
  if (window.__gcShortcutsBound) {
    return;
  }
  window.__gcShortcutsBound = true;
  if (location.pathname.startsWith("/specs")) {
    // Reveal the active row on deep links and tree remounts without moving the page.
    let previous;
    new MutationObserver(() => {
      const row = document.querySelector(".gc-spec-tree .q-tree__node--selected");
      if (!row || row === previous) return;
      previous = row;
      requestAnimationFrame(() => {
        const pane = row.closest(".gc-master-pane");
        if (!pane) return;
        const bounds = pane.getBoundingClientRect();
        const item = row.getBoundingClientRect();
        if (item.top < bounds.top || item.bottom > bounds.bottom) {
          pane.scrollTop += item.top - bounds.top - (bounds.height - item.height) / 2;
        }
      });
    }).observe(document.documentElement, {childList: true, subtree: true});
  }

  if (location.hash === "#search" && location.pathname === "/search") {
    const observer = new MutationObserver(() => {
      const input = document.querySelector(".gc-search-input input");
      if (input) { input.focus(); observer.disconnect(); }
    });
    observer.observe(document.documentElement, {childList: true, subtree: true});
  }
  window.gcFocusItem = (key) =>
    // Wait until Vue has replaced the list.
    setTimeout(() => document.querySelector(`[data-gc-item="${CSS.escape(key)}"]`)?.focus());

  // Scroll a list, never the page, to its selected entry, or to its beginning.
  window.gcRevealSelected = (selector) =>
    setTimeout(() => {
      const list = document.querySelector(selector);
      const entry = list?.querySelector('[aria-current="true"]');
      if (!entry) {
        if (list) list.scrollTop = 0;
        return;
      }
      const offset = entry.getBoundingClientRect().top - list.getBoundingClientRect().top;
      if (offset < 0 || offset + entry.offsetHeight > list.clientHeight) list.scrollTop += offset - 8;
    });

  document.addEventListener("keydown", function (event) {
    const isSearchCombo = (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k";
    if (!isSearchCombo) {
      return;
    }
    event.preventDefault();
    const input = document.querySelector(".gc-search-input input");
    if (input) {
      input.focus();
      input.select();
    } else {
      location.assign("/search#search");
    }
  });
})();
