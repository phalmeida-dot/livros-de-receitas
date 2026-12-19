(() => {
  const PAGE_W = 559;
  const PAGE_H = 794;
  const APP_VER = "14";

  const state = {
    catalog: null,
    searchIndex: [],
    bookCache: new Map(),
    currentBook: null,
    currentPage: 1,
    singleMode: window.innerWidth < 960,
    turning: false,
    generalBookFilter: "all",
    generalLimit: 48,
    deferredPrompt: null,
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

  // Register Service Worker for offline PWA
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register(`./sw.js?v=${APP_VER}`).then((r) => r.update()).catch(() => {});
    });
  }

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    state.deferredPrompt = e;
    $("nativeInstallWrap").hidden = false;
  });

  async function init() {
    const [catRes, idxRes] = await Promise.all([
      fetch(`./books/catalog.json?v=${APP_VER}`),
      fetch(`./books/search-index.json?v=${APP_VER}`),
    ]);
    state.catalog = await catRes.json();
    state.searchIndex = await idxRes.json();

    const totalRecs = state.catalog.books.reduce((acc, b) => acc + (b.recipeCount || 0), 0);
    $("totalRecipesCount").textContent = String(totalRecs);

    renderShelf();
    renderBookSwitcher();
    renderGeneralFilters();
    renderGeneralList();
    bindEvents();
    handleHashRoute();
  }

  function renderShelf() {
    const el = $("shelfPanel");
    el.innerHTML = state.catalog.books.map((b) => {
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

    el.querySelectorAll("[data-open-book]").forEach((card) => {
      const open = () => openBook(card.dataset.openBook, 1);
      card.addEventListener("click", open);
      card.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    });
  }

  function renderBookSwitcher() {
    const sel = $("bookSwitcher");
    sel.innerHTML = state.catalog.books.map((b) =>
      `<option value="${esc(b.id)}">${esc(b.volume)} · ${esc(b.title)}</option>`
    ).join("");
  }

  const SHORT_BOOK = { "salgados-mouta": "Salgados Mouta", "receitas-experimentadas": "Experimentadas", "doces-mouta": "Doces", "clube-das-acacias": "Acácias", "panificacao-artesanal": "Panificação", "cozinhart-vol1": "COZINHART", "paes-caseiros": "Pães Caseiros" };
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
    const q = norm(query);
    const terms = q ? q.split(" ").filter(Boolean) : [];
    return state.searchIndex.filter((item) => {
      if (bookFilter !== "all" && item.bookId !== bookFilter) return false;
      if (!terms.length) return true;
      return terms.every((t) => item.search.includes(t));
    });
  }

  function renderGeneralList() {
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
      card.addEventListener("click", () => openBook(card.dataset.gb, Number(card.dataset.gp), $("generalFilterInput").value || ""));
    });
  }

  // UNIFIED SEARCH MODAL (LUPA)
  function openSearchModal() {
    $("searchModal").hidden = false;
    setTimeout(() => $("globalSearchInput").focus(), 40);
    runGlobalSearch($("globalSearchInput").value);
  }
  function closeSearchModal() {
    $("searchModal").hidden = true;
  }

  function accentRegexPattern(term) {
    const map = {
      a: "[aáàâãä]", e: "[eéèêë]", i: "[iíìîï]",
      o: "[oóòôõö]", u: "[uúùûü]", c: "[cç]", n: "[nñ]"
    };
    return term.split("").map((ch) => map[ch] || ch.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("");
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
        openBook(btn.dataset.sb, Number(btn.dataset.sp), $("globalSearchInput").value || "");
      });
    });
  }

  // BOOK LOADER & 3D FLIPBOOK READER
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
    const pat = terms.slice(0, 4).map(accentRegexPattern).join("|");
    let re;
    try { re = new RegExp(`(${pat})`, "ig"); } catch (_) { return; }
    const walker = document.createTreeWalker(slot, NodeFilter.SHOW_TEXT, null);
    const nodes = [];
    let n;
    while ((n = walker.nextNode())) {
      if (n.nodeValue && re.test(n.nodeValue) && !n.parentElement.closest("script,style,mark")) {
        re.lastIndex = 0;
        nodes.push(n);
      }
    }
    for (const tn of nodes.slice(0, 40)) {
      const span = document.createElement("span");
      span.innerHTML = esc(tn.nodeValue).replace(re, '<mark class="page-hit">$1</mark>');
      tn.parentNode.replaceChild(span, tn);
    }
  }

  async function openBook(bookId, pageNum = 1, highlightQuery = "") {
    const book = await loadBookData(bookId);
    state.currentBook = book;
    state.currentPage = Math.max(1, Math.min(pageNum, book.pageCount));

    $("homeView").hidden = true;
    $("readerView").hidden = false;
    document.body.classList.add("in-reader");
    $("btnHome").hidden = false;
    $("readerControls").hidden = false;
    $("bookSwitcher").value = book.id;
    $("brandSub").textContent = `${book._meta.volume} · ${book.title}`;
    $("pageSlider").max = String(book.pageCount);

    renderToc(book);
    updateLayoutMode();
    renderSpread(false);
    if (pageNum > 1 || highlightQuery) flashTargetSlot(state.currentPage, highlightQuery);
    location.hash = `#${book.id}/p${state.currentPage}`;
  }

  function goHome() {
    state.currentBook = null;
    $("readerView").hidden = true;
    document.body.classList.remove("in-reader");
    $("homeView").hidden = false;
    $("btnHome").hidden = true;
    $("readerControls").hidden = true;
    $("brandSub").textContent = "Coleção Família Mouta & Almeida";
    if (location.hash) history.replaceState(null, "", location.pathname);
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
    if (pNum <= 1) return 1; // Cover alone on right
    return pNum % 2 === 0 ? pNum : pNum - 1; // Even page on left, odd on right
  }

  function renderSpread(animateDir = null) {
    const book = state.currentBook;
    if (!book) return;

    const spread = $("bookSpread");
    spread.classList.toggle("single-mode", state.singleMode);

    let leftNum = null, rightNum = null;
    if (state.singleMode) {
      rightNum = state.currentPage;
    } else if (state.currentPage === 1) {
      leftNum = 0; // blank inside cover
      rightNum = 1;
    } else {
      leftNum = normalizeSpreadPage(state.currentPage);
      rightNum = leftNum + 1 <= book.pageCount ? leftNum + 1 : 0;
    }

    $("slotLeft").innerHTML = leftNum ? getPageHtml(book, leftNum) : getPageHtml(book, 0);
    $("slotRight").innerHTML = rightNum ? getPageHtml(book, rightNum) : getPageHtml(book, 0);

    // Make internal TOC links inside rendered book pages clickable!
    wirePageLinks(spread);

    // Update footer controls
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
  }

  function getSpreadNums(book, pNum) {
    if (state.singleMode) return { left: 0, right: pNum };
    if (pNum <= 1) return { left: 0, right: 1 };
    const left = normalizeSpreadPage(pNum);
    const right = left + 1 <= book.pageCount ? left + 1 : 0;
    return { left, right };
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
        // Peel old page away to the left, immediately revealing new page sitting underneath!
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
        // Swing new page smoothly back from the left over old page!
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
        // Desktop FORWARD: slotRight IMMEDIATELY gets newR underneath; leaf flips oldR (front) -> newL (back)!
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
        // Desktop BACKWARD: slotLeft IMMEDIATELY gets newL underneath; leaf flips oldL (front) -> newR (back)!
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
      // Swap only the covered half (pixel-identical to the landed leaf -> ZERO jump!)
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
      // Update footer controls & URL without re-rendering untouched slot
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
      location.hash = `#${book.id}/p${state.currentPage}`;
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
    location.hash = `#${book.id}/p${state.currentPage}`;
  }

  function scaleBookToFit() {
    const wrap = $("stageWrap");
    const spread = $("bookSpread");
    if (!wrap || !spread || $("readerView").hidden) return;
    const availW = wrap.clientWidth - (window.innerWidth < 820 ? 18 : 112);
    const availH = wrap.clientHeight - 16;
    const natW = state.singleMode ? PAGE_W : PAGE_W * 2 + 2;
    const natH = PAGE_H;
    const scale = Math.min(availW / natW, availH / natH, 1.15);
    spread.style.transform = `scale(${scale.toFixed(4)})`;
  }

  function updateLayoutMode() {
    state.singleMode = window.innerWidth < 960;
    scaleBookToFit();
  }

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

  function handleHashRoute() {
    const h = location.hash.replace(/^#/, "");
    if (!h) return;
    const m = h.match(/^([a-z0-9-]+)(?:\/p(\d+))?$/);
    if (m && state.catalog.books.some((b) => b.id === m[1])) {
      openBook(m[1], m[2] ? Number(m[2]) : 1);
    }
  }

  function shareWhatsApp() {
    const baseUrl = `${window.location.origin}${window.location.pathname}`;
    let text = "";
    if (!$("readerView").hidden && state.currentBook) {
      const book = state.currentBook;
      const meta = book._meta || {};
      const page = state.currentPage || 1;
      const shareUrl = `${baseUrl}#${book.id}/p${page}`;
      const match = state.searchIndex.find((it) => it.bookId === book.id && it.page === page);
      const titleEl = document.querySelector("#readerView h2.rtitle, #readerView .exp-cont-bar .cont-title");
      const recTitle = (match && match.title) || (titleEl && titleEl.textContent.trim()) || "";
      if (recTitle && page > 1) {
        text = `Veja esta receita — *${recTitle}* (${meta.volume || ""} · ${book.title}): ${shareUrl}`;
      } else {
        text = `Veja o livro *${meta.volume || ""} — ${book.title}* da Biblioteca de Receitas da Família: ${shareUrl}`;
      }
    } else {
      text = `Confira a *Biblioteca de Receitas da Família* (7 livros completos com busca e modo offline): ${baseUrl}`;
    }
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener");
  }

  function bindEvents() {
    $("btnHome").addEventListener("click", goHome);
    $("brandHome").addEventListener("click", goHome);

    // Home tabs: Escolher Livro vs Modo Geral
    $("tabShelf").addEventListener("click", () => {
      $("tabShelf").classList.add("active");
      $("tabGeneral").classList.remove("active");
      $("shelfPanel").hidden = false;
      $("generalPanel").hidden = true;
    });
    $("tabGeneral").addEventListener("click", () => {
      $("tabGeneral").classList.add("active");
      $("tabShelf").classList.remove("active");
      $("shelfPanel").hidden = true;
      $("generalPanel").hidden = false;
    });
    $("generalFilterInput").addEventListener("input", () => {
      state.generalLimit = 48;
      renderGeneralList();
    });
    $("btnGeneralMore").addEventListener("click", () => {
      state.generalLimit += 60;
      renderGeneralList();
    });

    // Reader controls
    $("bookSwitcher").addEventListener("change", (e) => openBook(e.target.value, 1));
    $("btnPrev").addEventListener("click", () => turnPage(-1));
    $("btnNext").addEventListener("click", () => turnPage(1));
    $("pageSlider").addEventListener("input", (e) => goToPage(Number(e.target.value)));
    $("btnToc").addEventListener("click", () => {
      $("tocBackdrop").hidden = false;
      $("tocFilter").value = "";
      renderToc(state.currentBook);
      setTimeout(() => $("tocFilter").focus(), 40);
    });
    $("btnCloseToc").addEventListener("click", () => { $("tocBackdrop").hidden = true; });
    $("tocBackdrop").addEventListener("click", (e) => { if (e.target === $("tocBackdrop")) $("tocBackdrop").hidden = true; });
    $("tocFilter").addEventListener("input", (e) => renderToc(state.currentBook, e.target.value));

    $("btnPrint").addEventListener("click", () => {
      if (!state.currentBook) return;
      const url = state.currentBook._meta.printUrl;
      if (url) window.open(url, "_blank", "noopener");
    });

    // Click on left/right edges of book to flip pages
    $("slotLeft").addEventListener("click", (e) => { if (!e.target.closest("a, button, [data-goto-page]")) turnPage(-1); });
    $("slotRight").addEventListener("click", (e) => { if (!e.target.closest("a, button, [data-goto-page]")) turnPage(1); });

    // Touch swipe for mobile/tablet
    let touchX = 0;
    $("stageWrap").addEventListener("touchstart", (e) => { touchX = e.changedTouches[0].clientX; }, { passive: true });
    $("stageWrap").addEventListener("touchend", (e) => {
      const dx = e.changedTouches[0].clientX - touchX;
      if (Math.abs(dx) > 48) turnPage(dx < 0 ? 1 : -1);
    }, { passive: true });

    // Permanent Discreet Magnifying Glass (Unified Search)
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
        return;
      }
      if ((e.key === "/" || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k")) && document.activeElement.tagName !== "INPUT") {
        e.preventDefault();
        openSearchModal();
        return;
      }
      if (!$("readerView").hidden && $("searchModal").hidden && $("tocBackdrop").hidden) {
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


if ("serviceWorker" in navigator) {
  let refreshing = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (!refreshing) {
      refreshing = true;
      window.location.reload();
    }
  });
}
