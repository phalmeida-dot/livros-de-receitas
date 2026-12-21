(() => {
  const PAGE_W = 559;
  const PAGE_H = 794;
  const APP_VER = "15";

  const SHORT_BOOK = {
    "salgados-mouta": "Salgados",
    "receitas-experimentadas": "Experimentadas",
    "doces-mouta": "Doces",
    "clube-das-acacias": "Acácias",
    "panificacao-artesanal": "Panificação",
    "cozinhart-vol1": "Cozinhart",
    "paes-caseiros": "Pães Caseiros",
  };

  const state = {
    manifest: null,
    catalog: null,
    searchIndex: null,
    searchIndexPromise: null,
    bookCache: new Map(),
    recipesByBookCache: new Map(),
    videosData: null,
    videosPromise: null,
    cozinhaMod: null,
    currentBook: null,
    currentPage: 1,
    currentRoute: { view: "shelf" },
    singleMode: window.innerWidth < 960,
    turning: false,
    zoomed: false,
    generalBookFilter: "all",
    generalLimit: 48,
    deferredPrompt: null,
    readFontSize: Number(localStorage.getItem("mouta_read_font") || "20"),
    lastMode: localStorage.getItem("mouta_last_mode") || "cadernos",
    currentPageRecipes: [],
    currentPageVideoRecipe: null,
  };

  const $ = (id) => document.getElementById(id);

  function norm(s) {
    return String(s || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/\s+/g, " ")
      .trim();
  }

  function esc(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // Expose tiny shared API for lazy-loaded cozinha.js
  window.__MOUTA_APP__ = {
    APP_VER,
    norm,
    esc,
    getManifest: () => state.manifest,
    navigate: (hash) => navigateHash(hash),
    openBookPage: (bookId, page) => navigateHash(`#${bookId}/p${page}`),
    shareWhatsAppCustom: (text) => {
      window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener");
    },
    setModeSwitchUI: (mode) => updateModeSwitchUI(mode),
  };

  // Service Worker v15 — NEVER reload on first visit!
  if ("serviceWorker" in navigator) {
    const hadController = Boolean(navigator.serviceWorker.controller);
    window.addEventListener("load", () => {
      navigator.serviceWorker.register(`./sw.js?v=${APP_VER}`).then((reg) => {
        reg.update().catch(() => {});
        if (reg.waiting && hadController) showUpdateToast(reg.waiting);
        reg.addEventListener("updatefound", () => {
          const nw = reg.installing;
          if (!nw) return;
          nw.addEventListener("statechange", () => {
            if (nw.state === "installed" && navigator.serviceWorker.controller && hadController) {
              showUpdateToast(nw);
            }
          });
        });
      }).catch(() => {});
    });
  }

  function showUpdateToast(worker) {
    const toast = $("swUpdateToast");
    if (!toast) return;
    toast.hidden = false;
    $("btnSwReload").onclick = () => {
      worker.postMessage({ type: "SKIP_WAITING" });
      navigator.serviceWorker.addEventListener("controllerchange", () => window.location.reload(), { once: true });
    };
  }

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    state.deferredPrompt = e;
    if ($("nativeInstallWrap")) $("nativeInstallWrap").hidden = false;
  });

  // ------------------------------------------------------------------
  // FAST BOOT via data/manifest.json (~12 KB); search-index.json lazy
  // ------------------------------------------------------------------
  async function init() {
    const manRes = await fetch(`./data/manifest.json?v=${APP_VER}`);
    state.manifest = await manRes.json();
    state.catalog = {
      collectionTitle: state.manifest.collectionTitle,
      collectionSubtitle: state.manifest.collectionSubtitle,
      books: state.manifest.books,
    };

    const totalRecs = state.manifest.totals?.recipes || state.catalog.books.reduce((a, b) => a + (b.recipeCount || 0), 0);
    if ($("totalRecipesCount")) $("totalRecipesCount").textContent = String(totalRecs);
    const mb = ((state.manifest.totals?.offlineTotalBytes || 9500000) / (1024 * 1024)).toFixed(1).replace(".", ",");
    if ($("offlineBtnLabel")) {
      const done = localStorage.getItem("mouta_offline_v15") === "1";
      $("offlineBtnLabel").textContent = done
        ? `Coleção pronta para modo avião (${mb} MB)`
        : `Baixar coleção offline (~${mb} MB)`;
      if (done && $("btnOfflineDownload")) $("btnOfflineDownload").classList.add("is-ready");
    }

    // Paint Shelf IMMEDIATELY before search-index.json loads!
    renderShelf();
    renderBookSwitcher();
    renderGeneralFilters();
    bindEvents();
    await routeFromHash();

    // Load 841 KB search-index.json in background after initial paint
    const scheduleBg = window.requestIdleCallback || ((fn) => setTimeout(fn, 450));
    scheduleBg(() => { ensureSearchIndex().catch(() => {}); });
  }

  async function ensureSearchIndex() {
    if (state.searchIndex) return state.searchIndex;
    if (!state.searchIndexPromise) {
      state.searchIndexPromise = fetch(`./books/search-index.json?v=${APP_VER}`)
        .then((r) => r.json())
        .then((data) => {
          state.searchIndex = data;
          if (!$("generalPanel").hidden) renderGeneralList();
          if (!$("searchModal").hidden) runGlobalSearch($("globalSearchInput").value);
          return data;
        });
    }
    return state.searchIndexPromise;
  }

  async function ensureVideosData() {
    if (state.videosData) return state.videosData;
    if (!state.videosPromise) {
      state.videosPromise = fetch(`./data/videos.json?v=${APP_VER}`)
        .then((r) => r.json())
        .then((d) => { state.videosData = d; return d; })
        .catch(() => ({ byFicha: {}, byRecipe: {} }));
    }
    return state.videosPromise;
  }

  async function ensureBookRecipes(bookId) {
    if (state.recipesByBookCache.has(bookId)) return state.recipesByBookCache.get(bookId);
    const res = await fetch(`./data/recipes/${bookId}.json?v=${APP_VER}`);
    const list = await res.json();
    state.recipesByBookCache.set(bookId, list);
    return list;
  }

  async function loadCozinhaModule() {
    if (!state.cozinhaMod) {
      state.cozinhaMod = await import(`./cozinha.js?v=${APP_VER}`);
    }
    return state.cozinhaMod;
  }

  // ------------------------------------------------------------------
  // SHELF (7 Books + Fichário da Família)
  // ------------------------------------------------------------------
  function renderShelf() {
    const el = $("shelfPanel");
    const totals = state.manifest?.totals || { fichas: 697, recipes: 773, groups: 57, verifiedVideos: 130 };

    const booksHtml = state.catalog.books.map((b) => {
      const pdfHref = b.printUrl || "#";
      return `
        <article class="book-card" data-open-book="${esc(b.id)}" tabindex="0" role="button" aria-label="Abrir ${esc(b.title)}">
          <div class="book-cover-preview cov-${esc(b.theme)}">
            <div class="cov-top">
              <span>${esc(b.volume)}</span>
              <span class="cov-badge">${esc(b.badge)}</span>
            </div>
            <div>
              <h2 class="cov-title">${esc(b.title)}</h2>
              <div class="cov-sub">${esc(b.subtitle)}</div>
            </div>
            <div class="cov-stats">
              <span>${b.recipeCount} receitas</span>
              <span>${b.pageCount} páginas</span>
            </div>
          </div>
          <div class="book-card-body">
            <p class="book-card-desc">${esc(b.description)}</p>
            <div class="book-card-actions">
              <span class="open-cta">Folhear livro →</span>
              <div class="book-card-links">
                <a class="wa-mini" href="https://wa.me/?text=${encodeURIComponent(`Veja o livro *${b.volume} — ${b.title}* da Biblioteca de Receitas da Família: ${window.location.origin}${window.location.pathname}#${b.id}/p1`)}" target="_blank" rel="noopener" onclick="event.stopPropagation()" title="Compartilhar este livro no WhatsApp">WhatsApp</a>
                <a class="pdf-mini" href="${esc(pdfHref)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">PDF</a>
              </div>
            </div>
          </div>
        </article>
      `;
    }).join("");

    // Fichário da Família right beside the 7 volumes on the shelf!
    const ficharioHtml = `
      <article class="book-card fichario-card" id="openFicharioCard" tabindex="0" role="button" aria-label="Abrir Fichário da Família — Modo Cozinha">
        <div class="book-cover-preview cov-fichario">
          <div class="cov-top">
            <span>MODO COZINHA</span>
            <span class="cov-badge">Novo · v2</span>
          </div>
          <div>
            <h2 class="cov-title">Fichário da Família</h2>
            <div class="cov-sub">Acervo Unificado · Escalador, Timers, Vídeos &amp; Custo Real</div>
          </div>
          <div class="cov-stats">
            <span>${totals.fichas} fichas (${totals.recipes} receitas)</span>
            <span>${totals.groups} comparáveis</span>
          </div>
        </div>
        <div class="book-card-body">
          <p class="book-card-desc">Todas as receitas dos 7 volumes prontas para a bancada: checklist, multiplicador de porções, timers múltiplos, alertas de castanha, comparador lado a lado e vídeos integrados.</p>
          <div class="book-card-actions">
            <span class="open-cta fichario-cta">Abrir Fichário →</span>
            <div class="book-card-links">
              <span class="fichario-pill">${totals.fichasWithVideo || 65} com vídeo</span>
            </div>
          </div>
        </div>
      </article>
    `;

    el.innerHTML = booksHtml + ficharioHtml;

    el.querySelectorAll("[data-open-book]").forEach((card) => {
      const open = () => navigateHash(`#${card.dataset.openBook}/p1`);
      card.addEventListener("click", open);
      card.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    });

    const fCard = $("openFicharioCard");
    if (fCard) {
      const openF = () => navigateHash("#cozinha");
      fCard.addEventListener("click", openF);
      fCard.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openF(); } });
    }
  }

  function renderBookSwitcher() {
    const sel = $("bookSwitcher");
    sel.innerHTML = state.catalog.books.map((b) =>
      `<option value="${esc(b.id)}">${esc(b.volume)} · ${esc(b.title)}</option>`
    ).join("");
  }

  // ------------------------------------------------------------------
  // UNIFIED ROUTER (hashchange + popstate)
  // ------------------------------------------------------------------
  function navigateHash(targetHash) {
    const normalized = targetHash.startsWith("#") ? targetHash : "#" + targetHash;
    if (location.hash === normalized) {
      routeFromHash();
    } else {
      location.hash = normalized;
    }
  }

  function updateModeSwitchUI(mode) {
    state.lastMode = mode;
    try { localStorage.setItem("mouta_last_mode", mode); } catch (_) {}
    document.querySelectorAll("#modeSwitch .mode-sw-btn").forEach((btn) => {
      const active = btn.dataset.mode === mode;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }

  async function routeFromHash() {
    const raw = (location.hash || "").replace(/^#/, "");
    const [pathPart, queryPart] = raw.split("?");
    const params = new URLSearchParams(queryPart || "");
    const parts = pathPart.split("/").filter(Boolean);

    if (!parts.length || parts[0] === "estante") {
      showShelfView();
      return;
    }

    if (parts[0] === "cozinha") {
      await showCozinhaView({
        kind: parts[1] ? "ficha" : "catalog",
        fichaId: parts[1] || null,
        recipeId: parts[2] || null,
        tab: params.get("tab") || null,
      });
      return;
    }

    if (parts[0] === "comparar" && parts[1]) {
      await showCozinhaView({
        kind: "compare",
        groupId: parts[1],
      });
      return;
    }

    // Legacy & Original Book route: #<bookId> or #<bookId>/p<N>
    const bookId = parts[0];
    const exists = state.catalog?.books?.some((b) => b.id === bookId);
    if (exists) {
      const pm = (parts[1] || "").match(/^p(\d+)$/i);
      const pg = pm ? Number(pm[1]) : 1;
      await openBook(bookId, pg, "", false);
      return;
    }

    showShelfView();
  }

  function showShelfView() {
    state.currentBook = null;
    state.currentRoute = { view: "shelf" };
    $("readerView").hidden = true;
    $("cozinhaView").hidden = true;
    $("homeView").hidden = false;
    document.body.classList.remove("in-reader", "in-cozinha");
    $("btnHome").hidden = true;
    $("readerControls").hidden = true;
    $("brandSub").textContent = "Coleção Família Mouta & Almeida";
    updateModeSwitchUI("cadernos");
    window.scrollTo(0, 0);
    if (state.cozinhaMod && state.cozinhaMod.onLeaveView) state.cozinhaMod.onLeaveView();
  }

  async function showCozinhaView(route) {
    state.currentBook = null;
    state.currentRoute = { view: "cozinha", ...route };
    $("homeView").hidden = true;
    $("readerView").hidden = true;
    $("cozinhaView").hidden = false;
    document.body.classList.remove("in-reader");
    document.body.classList.add("in-cozinha");
    $("btnHome").hidden = false;
    $("readerControls").hidden = true;
    $("brandSub").textContent = route.kind === "compare"
      ? "Comparador de Versões · Vol. I a VII"
      : "Fichário da Família · Modo Cozinha";
    updateModeSwitchUI("fichas");
    window.scrollTo(0, 0);

    const mount = $("cozinhaView");
    if (!state.cozinhaMod) {
      mount.innerHTML = `<div class="cz-loading">Abrindo Fichário da Família...</div>`;
    }
    const mod = await loadCozinhaModule();
    await mod.renderCozinha(mount, route);
  }

  // ------------------------------------------------------------------
  // GENERAL MODE & UNIFIED SEARCH (100% v1 parity + lazy index)
  // ------------------------------------------------------------------
  function renderGeneralFilters() {
    const el = $("generalBookFilters");
    const chips = [
      { id: "all", label: "Todos os 7 livros" },
      ...state.catalog.books.map((b) => ({ id: b.id, label: `${b.volume} · ${SHORT_BOOK[b.id] || b.title}` }))
    ];
    el.innerHTML = chips.map((c) =>
      `<button class="gf-chip ${c.id === state.generalBookFilter ? "active" : ""}" data-gf="${esc(c.id)}">${esc(c.label)}</button>`
    ).join("");
    el.querySelectorAll("[data-gf]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.generalBookFilter = btn.dataset.gf;
        state.generalLimit = 48;
        renderGeneralFilters();
        renderGeneralList();
      });
    });
  }

  function filterEntries(query, bookFilter = "all") {
    if (!state.searchIndex) return [];
    const q = norm(query);
    const terms = q ? q.split(" ").filter(Boolean) : [];
    return state.searchIndex.filter((item) => {
      if (bookFilter !== "all" && item.bookId !== bookFilter) return false;
      if (!terms.length) return true;
      return terms.every((t) => item.search.includes(t));
    });
  }

  function renderGeneralList() {
    if (!state.searchIndex) {
      $("generalMeta").textContent = "Carregando índice completo dos 7 livros...";
      ensureSearchIndex();
      return;
    }
    const q = $("generalFilterInput").value || "";
    const matches = filterEntries(q, state.generalBookFilter);
    const shown = matches.slice(0, state.generalLimit);

    $("generalMeta").textContent = `Mostrando ${shown.length} de ${matches.length} itens na coleção unificada`;
    $("generalList").innerHTML = shown.map((it) => `
      <div class="gen-item" data-gb="${esc(it.bookId)}" data-gp="${it.page}">
        <div class="gen-item-top">
          <span class="vol-pill vp-${esc(it.theme)}">${esc(it.volume)} · ${esc(it.bookTitle)}</span>
          <span class="gen-item-pg">pág. ${it.page}</span>
        </div>
        <div class="gen-item-title">${esc(it.title)}</div>
        ${it.author ? `<div class="gen-item-author">— ${esc(it.author)}</div>` : ""}
        <div class="gen-item-snip">${esc(it.snippet)}</div>
      </div>
    `).join("");

    $("generalMoreWrap").hidden = shown.length >= matches.length;
    $("generalList").querySelectorAll(".gen-item").forEach((card) => {
      card.addEventListener("click", () => openBook(card.dataset.gb, Number(card.dataset.gp), $("generalFilterInput").value || "", true));
    });
  }

  function openSearchModal() {
    $("searchModal").hidden = false;
    setTimeout(() => $("globalSearchInput").focus(), 40);
    if (!state.searchIndex) {
      $("searchStatus").textContent = "Carregando índice dos 7 livros...";
      ensureSearchIndex();
    } else {
      runGlobalSearch($("globalSearchInput").value);
    }
  }
  function closeSearchModal() {
    $("searchModal").hidden = true;
  }

  function accentRegexPattern(term) {
    const map = {
      a: "[aáàâãä]", e: "[eéèêë]", i: "[iíìîï]",
      o: "[oóòôõö]", u: "[uúùûü]", c: "[cç]", n: "[nñ]"
    };
    return term.split("").map((ch) => map[ch] || ch.replace(/[.*+?^$()|[\]\\]/g, "\\$&")).join("");
  }

  function highlightText(text, query) {
    const safe = esc(text);
    const terms = norm(query).split(" ").filter((t) => t.length >= 2);
    if (!terms.length) return safe;
    const pat = terms.slice(0, 4).map(accentRegexPattern).join("|");
    try {
      const re = new RegExp(`(${pat})`, "ig");
      return safe.replace(re, "<mark>$1</mark>");
    } catch (_) {
      return safe;
    }
  }

  function runGlobalSearch(rawQuery) {
    if (!state.searchIndex) {
      $("searchStatus").textContent = "Carregando índice dos 7 livros...";
      ensureSearchIndex();
      return;
    }
    const q = (rawQuery || "").trim();
    const resEl = $("searchResults");
    if (!q) {
      $("searchStatus").textContent = `${state.searchIndex.length} receitas e seções indexadas nos 7 livros. Busque por título, nome ou ingrediente.`;
      resEl.innerHTML = "";
      return;
    }
    const matches = filterEntries(q, "all");
    $("searchStatus").textContent = matches.length
      ? `${matches.length} resultado(s) encontrado(s) nos 7 livros (mostrando até 60)`
      : `Nenhum resultado para "${q}". Tente outro termo ou ingrediente.`;

    resEl.innerHTML = matches.slice(0, 60).map((it) => `
      <button class="sr-card" data-sb="${esc(it.bookId)}" data-sp="${it.page}">
        <div class="sr-top">
          <span class="vol-pill vp-${esc(it.theme)}">${esc(it.volume)} · ${esc(it.bookTitle)}</span>
          <span class="gen-item-pg">${esc(it.category)} · pág. ${it.page}</span>
        </div>
        <div>
          <span class="sr-title">${highlightText(it.title, q)}</span>
          ${it.author ? `<span class="sr-author">— ${highlightText(it.author, q)}</span>` : ""}
        </div>
        <div class="sr-snip">${highlightText(it.snippet, q)}</div>
      </button>
    `).join("");

    resEl.querySelectorAll(".sr-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        closeSearchModal();
        openBook(btn.dataset.sb, Number(btn.dataset.sp), $("globalSearchInput").value || "", true);
      });
    });
  }

  // ------------------------------------------------------------------
  // ORIGINAL BOOK 3D FLIPBOOK READER (0/738 overflows preserved!)
  // ------------------------------------------------------------------
  async function loadBookData(bookId) {
    if (state.bookCache.has(bookId)) return state.bookCache.get(bookId);
    const meta = state.catalog.books.find((b) => b.id === bookId);
    if (!meta) throw new Error("Livro não encontrado: " + bookId);
    const res = await fetch(meta.dataUrl + (meta.dataUrl.includes("?") ? "&" : "?") + `v=${APP_VER}`);
    const data = await res.json();
    data._meta = meta;
    state.bookCache.set(bookId, data);
    return data;
  }

  function flashTargetSlot(targetPage, query = "") {
    const book = state.currentBook;
    if (!book) return;
    const nums = getSpreadNums(book, state.currentPage);
    const slot = (nums.left === targetPage) ? $("slotLeft") : (nums.right === targetPage ? $("slotRight") : null);
    if (!slot) return;
    slot.classList.remove("slot-flash");
    void slot.offsetWidth;
    slot.classList.add("slot-flash");
    setTimeout(() => slot.classList.remove("slot-flash"), 1400);

    const terms = norm(query).split(" ").filter((t) => t.length >= 2);
    if (!terms.length) return;
    const pat = terms.slice(0, 3).map(accentRegexPattern).join("|");
    let re;
    try { re = new RegExp(`(${pat})`, "ig"); } catch (_) { return; }
    const walker = document.createTreeWalker(slot, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) {
      const n = walker.currentNode;
      if (n.nodeValue && re.test(n.nodeValue) && !n.parentElement.closest("script,style,mark")) nodes.push(n);
      re.lastIndex = 0;
    }
    for (const n of nodes.slice(0, 40)) {
      const span = document.createElement("span");
      span.innerHTML = esc(n.nodeValue).replace(re, '<mark class="pg-hit">$1</mark>');
      n.parentNode.replaceChild(span, n);
    }
  }

  async function openBook(bookId, pageNum = 1, highlightQuery = "", pushHistory = true) {
    const book = await loadBookData(bookId);
    state.currentBook = book;
    state.currentPage = Math.max(1, Math.min(pageNum, book.pageCount));
    state.currentRoute = { view: "reader", bookId, page: state.currentPage };
    state.zoomed = false;
    $("bookStage").classList.remove("is-zoomed");

    if (state.cozinhaMod && state.cozinhaMod.onLeaveView) state.cozinhaMod.onLeaveView();
    $("homeView").hidden = true;
    $("cozinhaView").hidden = true;
    $("readerView").hidden = false;
    document.body.classList.remove("in-cozinha");
    document.body.classList.add("in-reader");
    $("btnHome").hidden = false;
    $("readerControls").hidden = false;
    $("bookSwitcher").value = book.id;
    $("brandSub").textContent = `${book._meta.volume} · ${book.title}`;
    $("pageSlider").max = String(book.pageCount);
    updateModeSwitchUI("cadernos");

    renderToc(book);
    updateLayoutMode();
    renderSpread(false);
    if (pageNum > 1 || highlightQuery) flashTargetSlot(state.currentPage, highlightQuery);

    const targetHash = `#${book.id}/p${state.currentPage}`;
    if (pushHistory && location.hash !== targetHash) {
      history.pushState(null, "", targetHash);
    } else if (location.hash !== targetHash) {
      history.replaceState(null, "", targetHash);
    }
  }

  function getPageHtml(book, pNum) {
    if (!book || pNum < 1 || pNum > book.pageCount) {
      return `<div class="pgw exp-page" style="background:#f4ece0;display:flex;align-items:center;justify-content:center;color:#b8a894;font-style:italic">❦</div>`;
    }
    const p = book.pages[pNum - 1];
    return p ? p.html : "";
  }

  function normalizeSpreadPage(pNum) {
    if (state.singleMode) return pNum;
    if (pNum <= 1) return 1;
    return pNum % 2 === 0 ? pNum : pNum - 1;
  }

  function getSpreadNums(book, pNum) {
    if (state.singleMode) return { left: 0, right: pNum };
    if (pNum <= 1) return { left: 0, right: 1 };
    const left = normalizeSpreadPage(pNum);
    const right = left + 1 <= book.pageCount ? left + 1 : 0;
    return { left, right };
  }

  function preloadNextPages(book, curPage) {
    const nextNums = [curPage + 1, curPage + 2, curPage + 3].filter((n) => n >= 1 && n <= book.pageCount);
    for (const n of nextNums) {
      const html = getPageHtml(book, n);
      const matches = html.match(/src="(\.\/assets\/[^"]+)"/g);
      if (matches) {
        for (const m of matches.slice(0, 3)) {
          const url = m.slice(5, -1);
          const img = new Image();
          img.src = url;
        }
      }
    }
  }

  async function updatePageBridges() {
    const book = state.currentBook;
    if (!book) return;
    const nums = getSpreadNums(book, state.currentPage);
    const visiblePages = [nums.left, nums.right].filter((n) => n > 0);
    try {
      const [recs, vids] = await Promise.all([ensureBookRecipes(book.id), ensureVideosData()]);
      const onPage = recs.filter((r) => visiblePages.includes(r.page));
      state.currentPageRecipes = onPage;
      $("btnCookPage").hidden = onPage.length === 0;
      const vidRec = onPage.find((r) => (vids.byRecipe && vids.byRecipe[r.id]) || (vids.byFicha && vids.byFicha[r.fichaId]));
      state.currentPageVideoRecipe = vidRec || null;
      $("btnVideoPage").hidden = !vidRec;
    } catch (_) {
      $("btnCookPage").hidden = true;
      $("btnVideoPage").hidden = true;
    }
  }

  function renderSpread() {
    const book = state.currentBook;
    if (!book) return;

    const spread = $("bookSpread");
    spread.classList.toggle("single-mode", state.singleMode);

    let leftNum = null, rightNum = null;
    if (state.singleMode) {
      rightNum = state.currentPage;
    } else if (state.currentPage === 1) {
      leftNum = 0;
      rightNum = 1;
    } else {
      leftNum = normalizeSpreadPage(state.currentPage);
      rightNum = leftNum + 1 <= book.pageCount ? leftNum + 1 : 0;
    }

    $("slotLeft").innerHTML = leftNum ? getPageHtml(book, leftNum) : getPageHtml(book, 0);
    $("slotRight").innerHTML = rightNum ? getPageHtml(book, rightNum) : getPageHtml(book, 0);
    wirePageLinks(spread);

    const lbl = state.singleMode
      ? `Página ${state.currentPage} / ${book.pageCount}`
      : (state.currentPage === 1
          ? `Capa (1 / ${book.pageCount})`
          : `Páginas ${leftNum}${rightNum ? "–" + rightNum : ""} / ${book.pageCount}`);
    $("pageIndicator").textContent = lbl;
    $("pageSlider").value = String(state.currentPage);
    $("btnPrev").disabled = state.currentPage <= 1;
    $("btnNext").disabled = state.singleMode
      ? state.currentPage >= book.pageCount
      : (rightNum === 0 || rightNum >= book.pageCount);

    scaleBookToFit();
    preloadNextPages(book, state.currentPage);
    updatePageBridges();
  }

  function resolveLinkPage(a) {
    if (!a) return NaN;
    if (a.dataset && a.dataset.gotoPage) return Number(a.dataset.gotoPage);
    const href = a.getAttribute("href") || "";
    const mp = href.match(/^#p-(\d+)$/);
    if (mp) return Number(mp[1]);
    const pgEl = a.querySelector(".pgnum, .ipg");
    if (pgEl) return Number(pgEl.textContent.trim());
    return NaN;
  }

  function wirePageLinks(root) {
    root.querySelectorAll("a[data-goto-page], a[href^='#p-'], a[href^='#rec-']").forEach((a) => {
      a.addEventListener("click", (e) => {
        const pg = resolveLinkPage(a);
        if (Number.isFinite(pg) && pg >= 1) {
          e.preventDefault();
          e.stopPropagation();
          goToPage(pg);
        }
      });
    });
  }

  function turnPage(dir) {
    const book = state.currentBook;
    if (!book || state.turning) return;

    let target;
    if (state.singleMode) {
      target = state.currentPage + dir;
    } else if (dir > 0) {
      target = state.currentPage === 1 ? 2 : normalizeSpreadPage(state.currentPage) + 2;
    } else {
      target = state.currentPage <= 2 ? 1 : normalizeSpreadPage(state.currentPage) - 2;
    }
    target = Math.max(1, Math.min(book.pageCount, target));
    if (target === state.currentPage) return;

    state.turning = true;
    const leaf = $("flipLeaf");
    const front = $("flipFront");
    const back = $("flipBack");
    const oldNums = getSpreadNums(book, state.currentPage);
    const newNums = getSpreadNums(book, target);

    leaf.className = "flip-leaf";
    leaf.style.transition = "none";

    if (state.singleMode) {
      if (dir > 0) {
        front.innerHTML = getPageHtml(book, oldNums.right);
        back.innerHTML = "";
        $("slotRight").innerHTML = getPageHtml(book, newNums.right);
        wirePageLinks($("slotRight"));
        leaf.classList.add("flip-single-next");
        leaf.hidden = false;
        void leaf.offsetWidth;
        leaf.style.transition = "";
        leaf.classList.add("turning");
      } else {
        front.innerHTML = getPageHtml(book, newNums.right);
        back.innerHTML = "";
        leaf.classList.add("flip-single-prev-start");
        leaf.hidden = false;
        void leaf.offsetWidth;
        leaf.style.transition = "";
        leaf.classList.add("turning");
      }
    } else {
      if (dir > 0) {
        front.innerHTML = getPageHtml(book, oldNums.right);
        back.innerHTML = getPageHtml(book, newNums.left);
        $("slotRight").innerHTML = getPageHtml(book, newNums.right);
        wirePageLinks($("slotRight"));
        leaf.classList.add("flip-next");
        leaf.hidden = false;
        void leaf.offsetWidth;
        leaf.style.transition = "";
        leaf.classList.add("turning");
      } else {
        front.innerHTML = getPageHtml(book, oldNums.left);
        back.innerHTML = getPageHtml(book, newNums.right);
        $("slotLeft").innerHTML = getPageHtml(book, newNums.left);
        wirePageLinks($("slotLeft"));
        leaf.classList.add("flip-prev");
        leaf.hidden = false;
        void leaf.offsetWidth;
        leaf.style.transition = "";
        leaf.classList.add("turning");
      }
    }

    const finish = () => {
      state.currentPage = target;
      if (state.singleMode) {
        if (dir < 0) {
          $("slotRight").innerHTML = getPageHtml(book, newNums.right);
          wirePageLinks($("slotRight"));
        }
      } else if (dir > 0) {
        $("slotLeft").innerHTML = getPageHtml(book, newNums.left);
        wirePageLinks($("slotLeft"));
      } else {
        $("slotRight").innerHTML = getPageHtml(book, newNums.right);
        wirePageLinks($("slotRight"));
      }
      const lbl = state.singleMode
        ? `Página ${state.currentPage} / ${book.pageCount}`
        : (state.currentPage === 1
            ? `Capa (1 / ${book.pageCount})`
            : `Páginas ${newNums.left}${newNums.right ? "–" + newNums.right : ""} / ${book.pageCount}`);
      $("pageIndicator").textContent = lbl;
      $("pageSlider").value = String(state.currentPage);
      $("btnPrev").disabled = state.currentPage <= 1;
      $("btnNext").disabled = state.singleMode
        ? state.currentPage >= book.pageCount
        : (newNums.right === 0 || newNums.right >= book.pageCount);

      leaf.hidden = true;
      leaf.className = "flip-leaf";
      state.turning = false;
      // replaceState on page turn so Back exits the book cleanly instead of flipping back 40 pages!
      history.replaceState(null, "", `#${book.id}/p${state.currentPage}`);
      preloadNextPages(book, state.currentPage);
      updatePageBridges();
    };

    let done = false;
    const onEnd = () => { if (!done) { done = true; leaf.removeEventListener("transitionend", onEnd); finish(); } };
    leaf.addEventListener("transitionend", onEnd);
    setTimeout(onEnd, 620);
  }

  function goToPage(pNum) {
    const book = state.currentBook;
    if (!book || !Number.isFinite(pNum)) return;
    const clamped = Math.max(1, Math.min(book.pageCount, pNum));
    state.currentPage = clamped;
    renderSpread();
    flashTargetSlot(clamped);
    history.replaceState(null, "", `#${book.id}/p${state.currentPage}`);
  }

  function scaleBookToFit() {
    const wrap = $("stageWrap");
    const spread = $("bookSpread");
    if (!wrap || !spread || $("readerView").hidden) return;
    const availW = wrap.clientWidth - (window.innerWidth < 820 ? 18 : 112);
    const availH = wrap.clientHeight - 16;
    const natW = state.singleMode ? PAGE_W : PAGE_W * 2 + 2;
    const natH = PAGE_H;
    const base = Math.min(availW / natW, availH / natH, 1.15);
    const mult = state.zoomed ? 1.55 : 1;
    spread.style.transform = `scale(${(base * mult).toFixed(4)})`;
  }

  function updateLayoutMode() {
    state.singleMode = window.innerWidth < 960;
    scaleBookToFit();
  }

  // ------------------------------------------------------------------
  // MODO LER (1-column readable overlay for Original Books)
  // ------------------------------------------------------------------
  function openReadMode() {
    const book = state.currentBook;
    if (!book) return;
    const nums = getSpreadNums(book, state.currentPage);
    const pagesToRead = [nums.left, nums.right].filter((n) => n > 0);
    $("readModeTitle").textContent = `${book._meta.volume} · ${book.title}`;
    $("readModeSub").textContent = `Página${pagesToRead.length > 1 ? "s" : ""} ${pagesToRead.join("–")} · Texto corrido em 1 coluna`;

    const body = $("readModeBody");
    body.style.fontSize = state.readFontSize + "px";
    body.innerHTML = pagesToRead.map((pg) => {
      const pObj = book.pages[pg - 1];
      const tmp = document.createElement("div");
      tmp.innerHTML = pObj ? pObj.html : "";
      tmp.querySelectorAll("img, .exp-runhead, .pgnum").forEach((el) => el.remove());
      const textBlocks = [];
      tmp.querySelectorAll("h1, h2, h3, h4, .rtitle, .lbl, .item, .para, p, .exp-prep-body, .exp-author, .tip-box").forEach((el) => {
        const t = el.textContent.replace(/\s+/g, " ").trim();
        if (!t) return;
        if (el.matches("h1,h2,h3,h4,.rtitle")) textBlocks.push(`<h2 class="rm-h2">${esc(t)}</h2>`);
        else if (el.matches(".lbl")) textBlocks.push(`<h3 class="rm-h3">${esc(t)}</h3>`);
        else if (el.matches(".exp-author")) textBlocks.push(`<p class="rm-author">${esc(t)}</p>`);
        else if (el.matches(".item.ing, .para.ing")) textBlocks.push(`<li class="rm-ing">${esc(t)}</li>`);
        else textBlocks.push(`<p class="rm-p">${esc(t)}</p>`);
      });
      const content = textBlocks.length
        ? textBlocks.join("")
        : `<p class="rm-p">${esc(tmp.textContent.replace(/\s+/g, " ").trim())}</p>`;
      return `<section class="rm-page"><div class="rm-pg-badge">Página ${pg}</div>${content}</section>`;
    }).join("");

    document.querySelectorAll("[data-read-font]").forEach((b) => {
      b.classList.toggle("active", Number(b.dataset.readFont) === state.readFontSize);
    });
    $("readModeModal").hidden = false;
  }

  function openCookFromPage(openVideoTab = false) {
    const list = state.currentPageRecipes;
    if (!list.length) return;
    if (openVideoTab && state.currentPageVideoRecipe) {
      const r = state.currentPageVideoRecipe;
      navigateHash(`#cozinha/${r.fichaId}/${r.id}?tab=video`);
      return;
    }
    if (list.length === 1) {
      const r = list[0];
      navigateHash(`#cozinha/${r.fichaId}/${r.id}`);
      return;
    }
    $("cookPickerList").innerHTML = list.map((r) => `
      <button class="cook-pick-btn" data-ficha="${esc(r.fichaId)}" data-rec="${esc(r.id)}">
        <strong>${esc(r.title)}</strong>
        <span>pág. ${r.page} ${r.author ? "· " + esc(r.author) : ""}</span>
      </button>
    `).join("");
    $("cookPickerList").querySelectorAll(".cook-pick-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("cookPickerModal").hidden = true;
        navigateHash(`#cozinha/${btn.dataset.ficha}/${btn.dataset.rec}`);
      });
    });
    $("cookPickerModal").hidden = false;
  }

  // ------------------------------------------------------------------
  // OFFLINE DOWNLOAD ("Baixar coleção offline" + storage.persist)
  // ------------------------------------------------------------------
  async function downloadOfflineCollection() {
    const btn = $("btnOfflineDownload");
    const progWrap = $("offlineProgress");
    const fill = $("offlineProgressFill");
    const txt = $("offlineProgressTxt");
    if (!state.manifest?.offlineBundle) return;

    btn.disabled = true;
    progWrap.hidden = false;
    const urls = [
      ...state.manifest.offlineBundle.books,
      ...state.manifest.offlineBundle.data,
      ...state.manifest.offlineBundle.webp,
    ];
    let done = 0;
    const cache = await caches.open("receitas-mouta-v15");
    if (navigator.storage && navigator.storage.persist) {
      navigator.storage.persist().catch(() => {});
    }

    const batchSize = 6;
    for (let i = 0; i < urls.length; i += batchSize) {
      const batch = urls.slice(i, i + batchSize);
      await Promise.all(batch.map(async (u) => {
        try {
          const hit = await cache.match(u, { ignoreSearch: true });
          if (!hit) {
            const res = await fetch(u);
            if (res && res.ok) await cache.put(u, res);
          }
        } catch (_) {}
        done++;
      }));
      const pct = Math.round((done / urls.length) * 100);
      fill.style.width = pct + "%";
      txt.textContent = `Baixando coleção: ${done}/${urls.length} arquivos (${pct}%)`;
    }

    try { localStorage.setItem("mouta_offline_v15", "1"); } catch (_) {}
    btn.disabled = false;
    btn.classList.add("is-ready");
    $("offlineBtnLabel").textContent = "Coleção pronta para modo avião ✓";
    txt.textContent = "Tudo salvo no aparelho! Pode abrir sem internet.";
  }

  // ------------------------------------------------------------------
  // TOC & WHATSAPP SHARE
  // ------------------------------------------------------------------
  function renderToc(book, filter = "") {
    $("tocTitle").textContent = book.title;
    $("tocSub").textContent = `${book.recipeCount} receitas · ${book.pageCount} páginas`;
    const q = norm(filter);
    const htmlParts = [];
    for (const sec of book.tocSections || []) {
      const items = q
        ? sec.items.filter((it) => norm(it.title + " " + (it.author || "")).includes(q))
        : sec.items;
      if (!items.length) continue;
      htmlParts.push(`<div class="toc-sec-lbl">${esc(sec.label)}</div>`);
      for (const it of items) {
        htmlParts.push(`
          <button class="toc-row" data-toc-pg="${it.page}">
            <span>${esc(it.title)} ${it.author ? `<span class="toc-row-who">(${esc(it.author)})</span>` : ""}</span>
            <span class="toc-row-pg">${it.page}</span>
          </button>
        `);
      }
    }
    $("tocBody").innerHTML = htmlParts.join("") || `<p style="color:var(--muted);font-size:13px">Nenhum item encontrado.</p>`;
    $("tocBody").querySelectorAll("[data-toc-pg]").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("tocBackdrop").hidden = true;
        goToPage(Number(btn.dataset.tocPg));
      });
    });
  }

  function shareWhatsApp() {
    if (state.currentRoute.view === "cozinha" && state.cozinhaMod && state.cozinhaMod.getShareText) {
      const txt = state.cozinhaMod.getShareText();
      window.open(`https://wa.me/?text=${encodeURIComponent(txt)}`, "_blank", "noopener");
      return;
    }
    const url = window.location.href;
    let text;
    if (state.currentBook) {
      text = `Veja *${state.currentBook._meta.volume} — ${state.currentBook.title}* (pág. ${state.currentPage}) na Biblioteca de Receitas da Família: ${url}`;
    } else {
      text = `Biblioteca de Receitas da Família Mouta & Almeida (7 volumes + Fichário da Família): ${url}`;
    }
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener");
  }

  // ------------------------------------------------------------------
  // EVENTS
  // ------------------------------------------------------------------
  function bindEvents() {
    window.addEventListener("hashchange", routeFromHash);
    window.addEventListener("popstate", routeFromHash);

    $("btnHome").addEventListener("click", () => navigateHash("#estante"));
    $("brandHome").addEventListener("click", () => navigateHash("#estante"));
    $("brandHome").addEventListener("keydown", (e) => { if (e.key === "Enter") navigateHash("#estante"); });

    // Top Mode Switch: Cadernos | Fichas
    document.querySelectorAll("#modeSwitch .mode-sw-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.mode;
        updateModeSwitchUI(mode);
        if (mode === "fichas") {
          navigateHash("#cozinha");
        } else {
          navigateHash("#estante");
        }
      });
    });

    // Shelf vs General Mode tabs
    $("tabShelf").addEventListener("click", () => {
      $("tabShelf").classList.add("active");
      $("tabGeneral").classList.remove("active");
      $("tabShelf").setAttribute("aria-selected", "true");
      $("tabGeneral").setAttribute("aria-selected", "false");
      $("shelfPanel").hidden = false;
      $("generalPanel").hidden = true;
    });
    $("tabGeneral").addEventListener("click", () => {
      $("tabGeneral").classList.add("active");
      $("tabShelf").classList.remove("active");
      $("tabGeneral").setAttribute("aria-selected", "true");
      $("tabShelf").setAttribute("aria-selected", "false");
      $("shelfPanel").hidden = true;
      $("generalPanel").hidden = false;
      renderGeneralList();
    });

    $("generalFilterInput").addEventListener("input", () => {
      state.generalLimit = 48;
      renderGeneralList();
    });
    $("btnGeneralMore").addEventListener("click", () => {
      state.generalLimit += 60;
      renderGeneralList();
    });

    // Offline collection download
    if ($("btnOfflineDownload")) {
      $("btnOfflineDownload").addEventListener("click", downloadOfflineCollection);
    }

    // Reader controls
    $("bookSwitcher").addEventListener("change", (e) => navigateHash(`#${e.target.value}/p1`));
    $("btnPrev").addEventListener("click", () => turnPage(-1));
    $("btnNext").addEventListener("click", () => turnPage(1));
    $("pageSlider").addEventListener("input", (e) => goToPage(Number(e.target.value)));
    $("btnToc").addEventListener("click", () => { $("tocBackdrop").hidden = false; $("tocFilter").focus(); });
    $("btnCloseToc").addEventListener("click", () => { $("tocBackdrop").hidden = true; });
    $("tocBackdrop").addEventListener("click", (e) => { if (e.target === $("tocBackdrop")) $("tocBackdrop").hidden = true; });
    $("tocFilter").addEventListener("input", (e) => { if (state.currentBook) renderToc(state.currentBook, e.target.value); });
    $("btnPrint").addEventListener("click", () => {
      const url = state.currentBook?._meta?.printUrl;
      if (url) window.open(url, "_blank", "noopener");
    });

    // Original Book v2 buttons (outside the leaf)
    $("btnReadMode").addEventListener("click", openReadMode);
    $("btnCloseReadMode").addEventListener("click", () => { $("readModeModal").hidden = true; });
    $("readModeModal").addEventListener("click", (e) => { if (e.target === $("readModeModal")) $("readModeModal").hidden = true; });
    document.querySelectorAll("[data-read-font]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.readFontSize = Number(btn.dataset.readFont);
        try { localStorage.setItem("mouta_read_font", String(state.readFontSize)); } catch (_) {}
        $("readModeBody").style.fontSize = state.readFontSize + "px";
        document.querySelectorAll("[data-read-font]").forEach((b) => b.classList.toggle("active", b === btn));
      });
    });

    $("btnCookPage").addEventListener("click", () => openCookFromPage(false));
    $("btnVideoPage").addEventListener("click", () => openCookFromPage(true));
    $("btnCloseCookPicker").addEventListener("click", () => { $("cookPickerModal").hidden = true; });
    $("cookPickerModal").addEventListener("click", (e) => { if (e.target === $("cookPickerModal")) $("cookPickerModal").hidden = true; });

    // Page flip clicks + double-tap zoom
    let lastTap = 0;
    $("bookStage").addEventListener("dblclick", (e) => {
      if (e.target.closest("a, button")) return;
      state.zoomed = !state.zoomed;
      $("bookStage").classList.toggle("is-zoomed", state.zoomed);
      scaleBookToFit();
    });
    $("slotLeft").addEventListener("click", (e) => { if (!e.target.closest("a, button, [data-goto-page]")) turnPage(-1); });
    $("slotRight").addEventListener("click", (e) => {
      const now = Date.now();
      if (now - lastTap < 280) {
        lastTap = 0;
        state.zoomed = !state.zoomed;
        $("bookStage").classList.toggle("is-zoomed", state.zoomed);
        scaleBookToFit();
        return;
      }
      lastTap = now;
      if (!e.target.closest("a, button, [data-goto-page]")) turnPage(1);
    });

    // Touch swipe for mobile/tablet
    let touchX = 0;
    $("stageWrap").addEventListener("touchstart", (e) => { touchX = e.changedTouches[0].clientX; }, { passive: true });
    $("stageWrap").addEventListener("touchend", (e) => {
      const dx = e.changedTouches[0].clientX - touchX;
      if (Math.abs(dx) > 48) turnPage(dx < 0 ? 1 : -1);
    }, { passive: true });

    // Unified Search (Lupa)
    $("btnSearch").addEventListener("click", openSearchModal);
    $("btnCloseSearch").addEventListener("click", closeSearchModal);
    $("searchModal").addEventListener("click", (e) => { if (e.target === $("searchModal")) closeSearchModal(); });
    $("globalSearchInput").addEventListener("input", (e) => runGlobalSearch(e.target.value));
    $("searchQuickChips").querySelectorAll("button[data-q]").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("globalSearchInput").value = btn.dataset.q;
        runGlobalSearch(btn.dataset.q);
      });
    });

    // WhatsApp Share
    $("btnShareWa").addEventListener("click", shareWhatsApp);

    // Install PWA Modal
    $("btnInstall").addEventListener("click", () => { $("installModal").hidden = false; });
    $("btnCloseInstall").addEventListener("click", () => { $("installModal").hidden = true; });
    $("installModal").addEventListener("click", (e) => { if (e.target === $("installModal")) $("installModal").hidden = true; });
    $("btnNativeInstall").addEventListener("click", async () => {
      if (!state.deferredPrompt) return;
      state.deferredPrompt.prompt();
      await state.deferredPrompt.userChoice;
      state.deferredPrompt = null;
      $("nativeInstallWrap").hidden = true;
    });

    // Keyboard shortcuts
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeSearchModal();
        $("tocBackdrop").hidden = true;
        $("installModal").hidden = true;
        $("readModeModal").hidden = true;
        $("cookPickerModal").hidden = true;
        return;
      }
      if ((e.key === "/" || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k")) && document.activeElement.tagName !== "INPUT") {
        e.preventDefault();
        openSearchModal();
        return;
      }
      if (!$("readerView").hidden && $("searchModal").hidden && $("tocBackdrop").hidden && $("readModeModal").hidden) {
        if (e.key === "ArrowRight") turnPage(1);
        if (e.key === "ArrowLeft") turnPage(-1);
      }
    });

    window.addEventListener("resize", () => {
      const wasSingle = state.singleMode;
      updateLayoutMode();
      if (wasSingle !== state.singleMode && state.currentBook) renderSpread();
    });
  }

  init().catch((err) => {
    console.error(err);
    $("shelfPanel").innerHTML = `<p style="color:#f8b4b4">Erro ao carregar a coleção: ${esc(err.message)}</p>`;
  });
})();
