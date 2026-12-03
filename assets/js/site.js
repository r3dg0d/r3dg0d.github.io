// r3dg0d.github.io — progressive enhancement only. Every piece of content is in the HTML;
// without this file the page is complete, just without filtering, search and the menu.
(() => {
  "use strict";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");

  // ---------- age (no-JS fallback is in the HTML) ----------
  const age = $("#age");
  if (age) {
    const [y, m, d] = age.dataset.birthday.split("-").map(Number);
    const now = new Date();
    let a = now.getFullYear() - y;
    if (now.getMonth() + 1 < m || (now.getMonth() + 1 === m && now.getDate() < d)) a--;
    if (a > 0 && a < 120) age.textContent = String(a);
  }

  // ---------- toast ----------
  const toast = $(".toast");
  let toastTimer = 0;
  const say = (msg) => {
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add("on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("on"), 1600);
  };

  // ---------- top bar: scrolled state, active section, sliding indicator ----------
  const root = document.documentElement;
  const onScroll = () => root.classList.toggle("scrolled", scrollY > 8);
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  const navLinks = $$('.nav a, .menu-sheet a');
  const indicator = $(".nav-indicator");
  const sections = $$("main > section[id]");
  let current = "";

  const moveIndicator = () => {
    const a = $(`.nav a[href="#${current}"]`);
    if (!indicator || !a || !a.offsetParent) return;
    indicator.style.width = a.offsetWidth + "px";
    indicator.style.transform = `translateX(${a.offsetLeft}px)`;
    indicator.classList.add("on");
  };
  const setCurrent = (id) => {
    if (id === current) return;
    current = id;
    navLinks.forEach((a) => {
      if (a.getAttribute("href") === "#" + id) a.setAttribute("aria-current", "true");
      else a.removeAttribute("aria-current");
    });
    moveIndicator();
  };
  // The section whose top most recently crossed 35% of the viewport is current.
  const pickSection = () => {
    const line = innerHeight * 0.35;
    let id = sections[0] && sections[0].id;
    for (const s of sections) if (s.getBoundingClientRect().top <= line) id = s.id;
    if (innerHeight + scrollY >= document.body.scrollHeight - 4) id = sections[sections.length - 1].id;
    setCurrent(id);
  };
  let ticking = false;
  addEventListener("scroll", () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => { pickSection(); ticking = false; });
  }, { passive: true });
  addEventListener("resize", moveIndicator, { passive: true });
  pickSection();
  if (document.fonts) document.fonts.ready.then(moveIndicator);

  // ---------- mobile menu ----------
  const menuBtn = $(".menu-btn");
  const menu = $("#menu");
  const setMenu = (open) => {
    if (!menuBtn || !menu) return;
    menu.hidden = !open;
    menuBtn.setAttribute("aria-expanded", String(open));
    menuBtn.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    $("use", menuBtn).setAttribute("href", open ? "#i-x" : "#i-menu");
    if (open) $("a", menu).focus();
  };
  if (menuBtn && menu) {
    menuBtn.addEventListener("click", () => setMenu(menu.hidden));
    menu.addEventListener("click", (e) => { if (e.target.closest("a")) setMenu(false); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !menu.hidden) { setMenu(false); menuBtn.focus(); }
    });
    document.addEventListener("click", (e) => {
      if (!menu.hidden && !e.target.closest("#menu, .menu-btn")) setMenu(false);
    });
    matchMedia("(min-width: 1000px)").addEventListener("change", (e) => { if (e.matches) setMenu(false); });
  }

  // ---------- project directory: category filter + text filter ----------
  const entries = $$(".entry");
  const filters = $$(".filter");
  const search = $("#dir-search");
  const count = $("#dir-count");
  const empty = $(".directory .empty");
  let cat = "all";
  const applyFilter = () => {
    const q = (search ? search.value : "").trim().toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const el of entries) {
      const ok = (cat === "all" || el.dataset.cat === cat) && q.every((w) => el.dataset.search.includes(w));
      el.hidden = !ok;
      if (ok) shown++;
    }
    if (empty) empty.hidden = shown !== 0;
    if (count) count.textContent = `Showing ${shown} of ${entries.length} projects`;
  };
  if (entries.length) {
    $$(".directory [hidden]").forEach((el) => { if (el.matches(".searchbox, .filters")) el.hidden = false; });
    filters.forEach((b) => b.addEventListener("click", () => {
      cat = b.dataset.filter;
      filters.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      applyFilter();
    }));
    if (search) search.addEventListener("input", applyFilter);
    applyFilter();
  }

  // ---------- copy buttons and palette swatches ----------
  $$("[data-copy]").forEach((b) => b.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(b.dataset.copy);
      say(b.classList.contains("swatch") ? `Copied ${b.dataset.copy}` : "Copied to clipboard");
    } catch {
      say("Copy failed: your browser blocked clipboard access");
    }
  }));

  // ---------- lightbox ----------
  const lightbox = $("#lightbox");
  if (lightbox && lightbox.showModal) {
    let img = null;
    $$("[data-lightbox]").forEach((b) => b.addEventListener("click", () => {
      const src = $("img", b);
      if (!img) { img = new Image(); img.decoding = "async"; lightbox.prepend(img); }
      img.src = b.dataset.lightbox;
      img.alt = src ? src.alt : "";
      img.width = 1600; img.height = 670;
      lightbox.showModal();
    }));
    $(".close", lightbox).addEventListener("click", () => lightbox.close());
    lightbox.addEventListener("click", (e) => { if (e.target === lightbox) lightbox.close(); });
  }

  // ---------- command palette (Ctrl/Cmd+K or "/") ----------
  const pal = $("#palette");
  const q = $("#palette-q");
  const list = $("#palette-list");
  if (pal && pal.showModal && q && list) {
    const items = [];
    $$(".nav a").forEach((a) => items.push({
      group: "Sections", title: a.textContent.trim().replace(/^\d/, ""), href: a.getAttribute("href"), icon: "home", desc: "",
    }));
    $$(".entry").forEach((el) => {
      const a = $(".entry-name", el);
      items.push({ group: "Projects", title: a.textContent.trim(), href: a.href, icon: "folder-git",
        desc: $(".entry-desc", el).textContent.trim(), search: el.dataset.search });
    });
    [["GitHub profile", "https://github.com/r3dg0d", "github"],
     ["All repositories", "https://github.com/r3dg0d?tab=repositories", "github"],
     ["Dotfiles", "https://github.com/r3dg0d/dotfiles", "terminal"],
     ["Site source", "https://github.com/r3dg0d/r3dg0d.github.io", "code"]]
      .forEach(([title, href, icon]) => items.push({ group: "Links", title, href, icon, desc: href.replace("https://", "") }));

    let results = [];
    let sel = 0;
    const svg = (name) => `<svg class="i" aria-hidden="true"><use href="#i-${name}"/></svg>`;
    const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const score = (it, words) => {
      const hay = (it.title + " " + (it.search || it.desc)).toLowerCase();
      if (!words.every((w) => hay.includes(w))) return -1;
      const t = it.title.toLowerCase();
      return words.reduce((s, w) => s + (t.startsWith(w) ? 3 : t.includes(w) ? 2 : 1), 0);
    };
    const render = () => {
      const words = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      results = words.length
        ? items.map((it) => [score(it, words), it]).filter(([s]) => s >= 0).sort((a, b) => b[0] - a[0]).map(([, it]) => it)
        : items.filter((it) => it.group !== "Projects" || /featured/.test(it.search || ""));
      sel = Math.min(sel, Math.max(results.length - 1, 0));
      if (!results.length) {
        list.innerHTML = '<p class="palette-empty">No matches.</p>';
        q.removeAttribute("aria-activedescendant");
        return;
      }
      let html = "", group = "";
      results.forEach((it, i) => {
        if (it.group !== group) { group = it.group; html += `<p class="palette-group" role="presentation">${esc(group)}</p>`; }
        html += `<div class="palette-item" role="option" id="pi-${i}" data-i="${i}" aria-selected="${i === sel}">` +
          `${svg(it.icon)}<span class="t">${esc(it.title)}</span><span class="d">${esc(it.desc || "")}</span></div>`;
      });
      list.innerHTML = html;
      q.setAttribute("aria-activedescendant", "pi-" + sel);
    };
    const highlight = () => {
      $$(".palette-item", list).forEach((el) => el.setAttribute("aria-selected", String(+el.dataset.i === sel)));
      q.setAttribute("aria-activedescendant", "pi-" + sel);
      const el = $("#pi-" + sel);
      if (el) el.scrollIntoView({ block: "nearest" });
    };
    const go = (it) => {
      if (!it) return;
      pal.close();
      if (it.href.startsWith("#")) {
        const t = document.getElementById(it.href.slice(1));
        if (t) {
          t.scrollIntoView({ behavior: reduced.matches ? "auto" : "smooth" });
          history.replaceState(null, "", it.href);
          t.setAttribute("tabindex", "-1");
          t.focus({ preventScroll: true });
        }
      } else location.href = it.href;
    };
    const open = () => {
      if (pal.open) return;
      q.value = ""; sel = 0; render();
      pal.showModal();
      q.focus();
    };
    $$("[data-palette-open]").forEach((b) => b.addEventListener("click", open));
    document.addEventListener("keydown", (e) => {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
      if ((e.key === "k" || e.key === "K") && (e.ctrlKey || e.metaKey)) { e.preventDefault(); pal.open ? pal.close() : open(); }
      else if (e.key === "/" && !typing && !pal.open) { e.preventDefault(); open(); }
    });
    q.addEventListener("input", () => { sel = 0; render(); });
    q.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); sel = (sel + 1) % (results.length || 1); highlight(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); sel = (sel - 1 + results.length) % (results.length || 1); highlight(); }
      else if (e.key === "Enter") { e.preventDefault(); go(results[sel]); }
    });
    list.addEventListener("click", (e) => { const el = e.target.closest(".palette-item"); if (el) go(results[+el.dataset.i]); });
    list.addEventListener("mousemove", (e) => {
      const el = e.target.closest(".palette-item");
      if (el && +el.dataset.i !== sel) { sel = +el.dataset.i; highlight(); }
    });
    pal.addEventListener("click", (e) => { if (e.target === pal) pal.close(); });
    const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
    $$(".search-btn kbd").forEach((k) => { k.textContent = isMac ? "⌘K" : "Ctrl K"; });
  }

  // ---------- entrance motion ----------
  const reveals = $$(".reveal, .project");
  if (!reduced.matches && "IntersectionObserver" in window) {
    const io = new IntersectionObserver((list) => {
      for (const e of list) {
        if (!e.isIntersecting) continue;
        const el = e.target;
        el.classList.add("in");
        io.unobserve(el);
        // Hand transforms back to the component (hover lift) once the entrance is done.
        setTimeout(() => el.classList.remove("reveal", "in"), 600);
      }
    }, { rootMargin: "0px 0px -6% 0px" });
    reveals.forEach((el) => { el.classList.add("reveal"); io.observe(el); });
  } else {
    reveals.forEach((el) => el.classList.add("in"));
  }
})();
