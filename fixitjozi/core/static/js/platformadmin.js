"use strict";
(() => {
  const body = document.body;
  const sidebar = document.getElementById("sa-sidebar");
  const collapseButton = document.querySelector("[data-sidebar-collapse]");
  const openButton = document.querySelector("[data-drawer-open]");
  const closeButton = document.querySelector("[data-drawer-close]");
  const mobile = window.matchMedia("(max-width: 760px)");
  const tablet = window.matchMedia("(min-width: 761px) and (max-width: 1100px)");
  if (!sidebar) return;

  const readPreference = () => {
    try { return localStorage.getItem("fixit-system-sidebar"); }
    catch { return null; }
  };
  const savePreference = value => {
    try { localStorage.setItem("fixit-system-sidebar", value); }
    catch { /* Keep the preference for this page only. */ }
  };
  const setCollapsed = collapsed => {
    body.classList.toggle("sa-collapsed", collapsed);
    body.classList.toggle("sa-expanded", !collapsed);
    if (collapseButton) {
      collapseButton.setAttribute("aria-expanded", String(!collapsed));
      collapseButton.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
      collapseButton.title = collapsed ? "Expand sidebar" : "Collapse sidebar";
    }
  };
  const stored = readPreference();
  setCollapsed(stored === "collapsed" || (stored === null && tablet.matches));

  const focusable = () => [...sidebar.querySelectorAll("a[href], button:not([disabled]), summary, input:not([disabled])")]
    .filter(element => !element.closest("[hidden]") && element.getClientRects().length > 0);
  const setDrawer = open => {
    body.classList.toggle("sa-drawer-open", open);
    sidebar.inert = mobile.matches && !open;
    if (mobile.matches && open) {
      sidebar.setAttribute("role", "dialog");
      sidebar.setAttribute("aria-modal", "true");
    } else {
      sidebar.removeAttribute("role");
      sidebar.removeAttribute("aria-modal");
    }
    if (openButton) openButton.setAttribute("aria-expanded", String(open));
    if (open && mobile.matches) focusable()[0]?.focus();
    else if (!open && mobile.matches) openButton?.focus();
  };

  if (collapseButton) {
    collapseButton.addEventListener("click", () => {
      const collapsed = !body.classList.contains("sa-collapsed");
      setCollapsed(collapsed);
      savePreference(collapsed ? "collapsed" : "expanded");
    });
  }
  openButton?.addEventListener("click", () => setDrawer(true));
  closeButton?.addEventListener("click", () => setDrawer(false));
  sidebar.addEventListener("click", event => {
    if (mobile.matches && event.target.closest("a[href]")) setDrawer(false);
  });
  document.addEventListener("keydown", event => {
    if (!mobile.matches || !body.classList.contains("sa-drawer-open")) return;
    if (event.key === "Escape") {
      event.preventDefault();
      setDrawer(false);
      return;
    }
    if (event.key !== "Tab") return;
    const items = focusable();
    if (!items.length) return;
    const first = items[0], last = items[items.length - 1];
    if (event.shiftKey && (document.activeElement === first || !sidebar.contains(document.activeElement))) {
      event.preventDefault(); last.focus();
    } else if (!event.shiftKey && (document.activeElement === last || !sidebar.contains(document.activeElement))) {
      event.preventDefault(); first.focus();
    }
  });
  const updateViewport = () => {
    if (mobile.matches) {
      sidebar.inert = !body.classList.contains("sa-drawer-open");
      body.classList.remove("sa-drawer-open");
      sidebar.removeAttribute("role");
      sidebar.removeAttribute("aria-modal");
      openButton?.setAttribute("aria-expanded", "false");
    } else {
      sidebar.inert = false;
      body.classList.remove("sa-drawer-open");
      openButton?.setAttribute("aria-expanded", "false");
      if (readPreference() === null) setCollapsed(tablet.matches);
    }
  };
  mobile.addEventListener("change", updateViewport);
  tablet.addEventListener("change", () => {
    if (!mobile.matches && readPreference() === null) setCollapsed(tablet.matches);
  });
  updateViewport();
})();
